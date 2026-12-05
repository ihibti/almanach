from __future__ import annotations

import json
import time
import math
import tomllib
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timedelta, timezone
from threading import Lock

from farmanach.config import settings
from farmanach.core.probe import volumetric_to_swi
from farmanach.core.round import FarmDecision, farm_decision
from farmanach.core.runbook import DEFAULT_PATH, load_runbook
from farmanach.core.sensitivity import reading_sensitivity, run_probabilities
from farmanach.core.table_run import hindsight_action, plot_forecasts, read_farm, read_probabilities
from farmanach.db import insert_rows, latest_rows, query_rows
from farmanach.desk import progress
from farmanach.desk.flow import Outcome, deliberate
from farmanach.desk.llm import LLM, MistralLLM
from farmanach.desk.rows import answered_ask_row, ask_row, expired_ask_row, decision_rows, forecast_summary, outbox_row, output_rows, round_plan
from farmanach.desk.trace import LangfuseTracer, Tracer
from farmanach.views import decided_outbox_row
from farmanach.forecast.service import forecast_cutoff

INPUTS = "history"
_answer_lock = Lock()


@dataclass(frozen=True)
class Reading:
    ask_id: str
    cell_id: int
    volumetric: float
    swi: float
    forecast_run: str


@dataclass(frozen=True)
class RunResult:
    run_id: str
    trace_id: str
    action: str
    start_date: date | None
    ask_id: str | None
    outbox_id: str | None
    trace_url: str = ""
    reason: str = ""
    hinge_factor: str = ""
    title: str = ""
    message: str = ""
    rule_action: str = ""
    table_action: str = ""
    farm_chance: float | None = None
    cost_loss_ratio: float | None = None
    cost_usd: float | None = None
    seconds: float | None = None


def plot_names(plots: Sequence[Mapping], hinge_plot_id: str) -> dict[str, str]:
    names: dict[str, str] = {}
    for plot in plots:
        cell = str(int(plot["cell_id"]))
        if plot["plot_id"] == hinge_plot_id or cell not in names:
            names[cell] = str(plot["plot_id"])
    return names


def with_plot_names(text: str, names: Mapping[str, str]) -> str:
    for cell, plot_id in names.items():
        text = text.replace(cell, plot_id)
    return text


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def runbook_entries() -> dict:
    with open(DEFAULT_PATH, "rb") as handle:
        raw = tomllib.load(handle)
    entries = {key: {"value": entry.get("value"), "note": entry.get("note", "")} for key, entry in raw.items()}
    entries["cost_loss_ratio"] = {"value": round(load_runbook().cost_loss_ratio, 3), "note": "Derived: pass_cost_eur_ha divided by pass_loss_eur_ha. Start when the chance of crossing the trigger exceeds it."}
    return entries


def read_quantiles(cell_ids: list[int], cutoff: date, model_size: str, forecast_run: str | None) -> list[dict]:
    database = settings().clickhouse_database
    if forecast_run:
        return query_rows(f"SELECT cell_id, lead_day, quantiles FROM {database}.forecasts WHERE run_id = %(run)s ORDER BY cell_id, lead_day", {"run": forecast_run})
    return query_rows(
        f"""
        SELECT cell_id, lead_day, argMax(quantiles, made_at) AS quantiles
        FROM {database}.forecasts
        WHERE variable = 'swi' AND cutoff = %(cutoff)s AND model_size = %(size)s AND inputs = %(inputs)s AND anchored_by = '' AND cell_id IN %(cells)s
        GROUP BY cell_id, lead_day ORDER BY cell_id, lead_day
        """,
        {"cutoff": cutoff, "size": model_size, "inputs": INPUTS, "cells": cell_ids},
    )


def gather(farm_id: str, cutoff: date, model_size: str, reading: Reading | None, tracer: Tracer) -> tuple[dict, FarmDecision, list[dict], float, list[str]]:
    database = settings().clickhouse_database
    runbook = load_runbook()
    with tracer.step("clickhouse.farm", "tool", input={"farm_id": farm_id}) as handle:
        reel, plots = read_farm(farm_id)
        handle.done(output={"plots": len(plots), "reel_ha_per_day": reel})
    cells = sorted({int(plot["cell_id"]) for plot in plots})
    with tracer.step("clickhouse.forecast", "tool", input={"cells": cells, "cutoff": cutoff.isoformat(), "model_size": model_size, "anchored_by": reading.ask_id if reading else ""}) as handle:
        if reading:
            p_by_cell, forecast_runs = run_probabilities(reading.forecast_run), [reading.forecast_run]
        else:
            p_by_cell, forecast_runs = read_probabilities(cells, cutoff, model_size, INPUTS)
        handle.done(output={"cells_with_forecast": len(p_by_cell), "forecast_runs": forecast_runs})
    if sorted(p_by_cell) != cells:
        with tracer.step("timestral.forecast", "tool", input={"cells": cells, "cutoff": cutoff.isoformat(), "model_size": model_size, "horizon_days": 14}) as handle:
            forecast_run = forecast_cutoff(cutoff, model_size=model_size, cell_ids=cells)
            p_by_cell, forecast_runs = run_probabilities(forecast_run), [forecast_run]
            handle.done(output={"forecast_run": forecast_run})
    with tracer.step("clickhouse.evidence", "tool", input={"tables": ["forecasts", "sim2_daily", "backtest_scores", "nwp_previous_runs", "analog_years"]}) as handle:
        quantiles = read_quantiles(cells, cutoff, model_size, reading.forecast_run if reading else None)
        soil = {str(row["cell_id"]): round(float(row["swi"]), 3) for row in query_rows(f"SELECT cell_id, swi FROM {database}.sim2_daily WHERE date = %(day)s AND cell_id IN %(cells)s", {"day": cutoff, "cells": cells})}
        scores = query_rows(
            f"""
            SELECT season, model_size, lead_day, method, round(mae, 3) AS error, round(coverage, 2) AS coverage, round(brier_skill, 2) AS brier_skill, round(value, 2) AS decision_value
            FROM {database}.backtest_scores FINAL
            WHERE lead_day IN (3, 7, 14) AND inputs = %(inputs)s AND season < %(season)s
              AND model_size = (SELECT if(countIf(model_size = %(size)s) > 0, %(size)s, '5M') FROM {database}.backtest_scores WHERE season < %(season)s)
            ORDER BY season, lead_day, method
            """,
            {"inputs": INPUTS, "size": model_size, "season": cutoff.year},
        )
        rain = query_rows(
            f"""
            SELECT dateDiff('day', toDate(%(day)s), valid_date) AS days_ahead, round(avg(value), 1) AS mean_mm
            FROM {database}.nwp_previous_runs FINAL
            WHERE variable = 'precipitation' AND cell_id IN %(cells)s AND valid_date > %(day)s AND valid_date <= addDays(toDate(%(day)s), 7)
              AND lead_day = dateDiff('day', toDate(%(day)s), valid_date)
            GROUP BY days_ahead ORDER BY days_ahead
            """,
            {"day": cutoff, "cells": cells},
        )
        analogs = query_rows(
            f"SELECT analog_year, round(avg(distance), 3) AS distance, round(avg(days_to_trigger)) AS days_to_trigger FROM {database}.analog_years FINAL WHERE cutoff = %(day)s AND cell_id IN %(cells)s GROUP BY analog_year ORDER BY distance LIMIT 10",
            {"day": cutoff, "cells": cells},
        )
        similar = query_rows(
            f"SELECT uniqExact(analog_year) AS years, count() AS pairs, countIf(days_to_trigger <= 7) AS within_7, countIf(days_to_trigger <= 14) AS within_14 FROM {database}.analog_years FINAL WHERE cutoff = %(day)s AND cell_id IN %(cells)s",
            {"day": cutoff, "cells": cells},
        )
        similar = similar[0] if similar else {"pairs": 0, "within_7": 0, "within_14": 0}
        history = query_rows(f"SELECT count() AS n, toYear(min(date)) AS first_year FROM {database}.sim2_daily", {})
        history = history[0] if history else {"n": 0, "first_year": 0}
        handle.done(output={
            "forecast_rows": len(quantiles), "score_rows": len(scores), "rain_days": len(rain), "similar_years": len(analogs),
            "rain_next_7_days_mm": round(sum(float(row["mean_mm"] or 0) for row in rain), 1) if rain else None,
            "similar_share_within_7": round(similar["within_7"] / similar["pairs"], 2) if similar["pairs"] else None,
            "similar_share_within_14": round(similar["within_14"] / similar["pairs"], 2) if similar["pairs"] else None,
            "history_rows": int(history["n"]), "history_since": int(history["first_year"]),
        })
    if reading:
        soil[str(reading.cell_id)] = round(reading.swi, 3)
    forecasts = plot_forecasts(plots, p_by_cell)
    table = farm_decision(forecasts, reel, runbook.cost_loss_ratio, runbook.band, runbook.review_days)
    rule = farm_decision(forecasts, reel, runbook.cost_loss_ratio, 0.0, runbook.review_days)
    facts = {
        "farm_id": farm_id,
        "cutoff": cutoff.isoformat(),
        "review_on": (cutoff + timedelta(days=runbook.review_days)).isoformat(),
        "soil_now": soil,
        "forecast": {"model": f"Timestral {model_size}, history only, 14 days", "by_cell": forecast_summary(quantiles, p_by_cell)},
        "backtest": {"note": "national scores of this method on all 9,892 cells; persistence is the baseline", "scores": scores} if scores else None,
        "rain_forecast": {"source": "ECMWF forecast as issued on the cutoff day, mean over the farm's cells", "days": rain} if rain else None,
        "analogs": analogs or None,
        "reading": {"cell_id": reading.cell_id, "volume_fraction": reading.volumetric, "swi": round(reading.swi, 3)} if reading else None,
        "rule": {
            "trigger_swi": runbook.trigger_swi,
            "cost_loss_ratio": round(runbook.cost_loss_ratio, 3),
            "band": runbook.band,
            "review_days": runbook.review_days,
            "farm_chance": round(rule.probability, 3),
            "rule_action": rule.action,
            "table_action": table.action,
            "within_band": table.action == "ask",
        },
        "round": round_plan(rule, plots, reel, cutoff),
        "runbook": runbook_entries(),
    }
    return facts, rule, plots, reel, forecast_runs


def run_farm(
    farm_id: str,
    cutoff: date,
    mode: str = "agents",
    llm: LLM | None = None,
    tracer: Tracer | None = None,
    model_size: str = "28M",
    reading: Reading | None = None,
    record_actions: bool = True,
    language: str = "en",
) -> RunResult:
    s = settings()
    runbook = load_runbook()
    if tracer is None and not (s.langfuse_public_key and s.langfuse_secret_key):
        raise RuntimeError("Langfuse public and secret keys are required for an agent run")
    if llm is None and not s.mistral_api_key:
        raise RuntimeError("MISTRAL_API_KEY is required for an agent run")
    llm = llm or MistralLLM()
    tracer = tracer or LangfuseTracer(session_id=f"{farm_id}:{cutoff.isoformat()}", tags=(mode, "answer" if reading else "first-run"))
    run_id = f"{mode}-{cutoff.isoformat()}-{uuid.uuid4().hex[:8]}"
    started = time.monotonic()
    models = {"orchestrator": s.orchestrator_model, "subagent": s.subagent_model}
    with tracer.step("farmanach.run", "agent", input={"farm_id": farm_id, "cutoff": cutoff.isoformat(), "mode": mode, "run_id": run_id, "reading": asdict(reading) if reading else None}) as root:
        facts, rule, plots, reel, forecast_runs = gather(farm_id, cutoff, model_size, reading, tracer)
        facts["language"] = language

        def what_if() -> dict:
            with tracer.step("timestral.reading_check", "tool", input={"cells": sorted({int(plot["cell_id"]) for plot in plots}), "shift_swi": runbook.reading_range_swi, "forecasts": 3}) as handle:
                result = reading_sensitivity(farm_id, cutoff, model_size=model_size)
                check = {
                    "reading_lower": {"chance": round(result.low.probability, 3), "action": result.low.action},
                    "as_modelled": {"chance": round(result.as_is.probability, 3), "action": result.as_is.action},
                    "reading_higher": {"chance": round(result.high.probability, 3), "action": result.high.action},
                    "shift_swi": runbook.reading_range_swi,
                    "could_change_action": result.could_change_action,
                }
                handle.done(output=check)
                return check

        outcome: Outcome = deliberate(facts, llm, models, tracer, mode, what_if)
        trace_id, now = tracer.trace_id(), now_utc()
        plan = facts["round"]
        names = plot_names(plots, plan["hinge_plot_id"])
        outcome = replace(
            outcome,
            reason=with_plot_names(outcome.reason, names),
            hinge_factor=with_plot_names(outcome.hinge_factor, names),
            draft={key: with_plot_names(value, names) if isinstance(value, str) else value for key, value in outcome.draft.items()} if outcome.draft else outcome.draft,
        )
        note = {"model_size": model_size, "inputs": INPUTS, "forecast_runs": forecast_runs, "reel_ha_per_day": reel, "rule_action": outcome.rule_action, "table_action": outcome.table_action, "anchored_by": reading.ask_id if reading else "", "reading_volumetric": reading.volumetric if reading else None}
        with tracer.step("clickhouse.write", "tool", input={"tables": ["agent_outputs", "decisions", "asks", "outbox"]}) as handle:
            insert_rows("agent_outputs", output_rows(outcome.steps, run_id, trace_id, now))
            insert_rows("decisions", decision_rows(run_id, farm_id, cutoff, rule, outcome, runbook.cost_loss_ratio, note, mode, trace_id))
            ask_id = outbox_id = None
            if not record_actions:
                pass
            elif outcome.action == "ask":
                ask_id = f"ask-{uuid.uuid4().hex[:10]}"
                insert_rows("asks", [ask_row(ask_id, run_id, plan["hinge_plot_id"], outcome, now)])
            elif outcome.action == "start":
                outbox_id = f"order-{uuid.uuid4().hex[:10]}"
                insert_rows("outbox", [outbox_row(outbox_id, run_id, farm_id, outcome, plan, trace_id, now)])
            handle.done(output={"agent_outputs": len(outcome.steps), "ask_id": ask_id, "outbox_id": outbox_id})
        root.done(output={"action": outcome.action, "reason": outcome.reason, "hinge_factor": outcome.hinge_factor, "ask_id": ask_id, "outbox_id": outbox_id})
    tracer.score("table_agreement", 1.0 if outcome.action == outcome.table_action else 0.0, f"table: {outcome.table_action}")
    tracer.score("rule_agreement", 0.0 if outcome.differs_from_rule else 1.0, f"cost-loss rule: {outcome.rule_action}")
    tracer.score("asked", 1.0 if outcome.action == "ask" else 0.0)
    tracer.score("grounding", outcome.grounding, "share of cited runbook keys that exist")
    if outcome.cost_usd is not None:
        tracer.score("cost_usd", outcome.cost_usd, "model calls of this run at list prices")
    try:
        hindsight = hindsight_action(farm_id, cutoff)
        tracer.score("hindsight_match", 1.0 if outcome.action == hindsight else 0.0, f"with what happened next: {hindsight}")
    except (ValueError, IndexError, KeyError):
        pass
    tracer.flush()
    draft = outcome.draft or {}
    return RunResult(
        run_id, trace_id, outcome.action, date.fromisoformat(plan["start_date_if_started"]) if outcome.action == "start" else None, ask_id, outbox_id,
        tracer.url(), outcome.reason, outcome.hinge_factor, draft.get("title", ""), draft.get("message", ""), outcome.rule_action, outcome.table_action,
        facts["rule"]["farm_chance"], facts["rule"]["cost_loss_ratio"], None if outcome.cost_usd is None else round(outcome.cost_usd, 5), round(time.monotonic() - started, 1),
    )


def answer_ask(ask_id: str, value: float, llm: LLM | None = None, tracer: Tracer | None = None, language: str = "en") -> RunResult:
    if not math.isfinite(value):
        raise ValueError("probe reading must be finite")
    with _answer_lock:
        return _answer_ask(ask_id, value, llm, tracer, language)


def _answer_ask(ask_id: str, value: float, llm: LLM | None, tracer: Tracer | None, language: str) -> RunResult:
    database = settings().clickhouse_database
    asks = latest_rows("asks", "ask_id", "ask_id = %(ask)s", {"ask": ask_id})
    if not asks:
        raise ValueError(f"unknown ask {ask_id!r}")
    ask = asks[0]
    if ask["kind"] != "probe_reading":
        raise ValueError("only a probe reading can be answered with a numeric value")
    if ask["status"] not in {"open", "answered"}:
        raise ValueError(f"ask {ask_id} is already {ask['status']}")
    if ask["status"] == "answered" and (ask.get("value") is None or abs(float(ask["value"]) - value) > 1e-6):
        raise ValueError("this ask has already been answered with a different reading")
    runs = query_rows(f"SELECT farm_id, cutoff, source, any(inputs) AS inputs FROM {database}.decisions WHERE run_id = %(run)s GROUP BY farm_id, cutoff, source", {"run": ask["run_id"]})
    if not runs:
        raise ValueError(f"ask {ask_id} points to a run with no decision")
    farm_id, cutoff, mode = runs[0]["farm_id"], runs[0]["cutoff"], runs[0]["source"]
    model_size = json.loads(runs[0]["inputs"]).get("model_size", "28M")
    prior = query_rows(f"SELECT run_id, trace_id, action, start_date, JSONExtractFloat(inputs, 'reading_volumetric') AS reading FROM {database}.decisions WHERE JSONExtractString(inputs, 'anchored_by') = %(ask)s ORDER BY made_at DESC, run_id DESC LIMIT 1", {"ask": ask_id})
    if prior:
        decision = prior[0]
        if abs(decision["reading"] - value) > 1e-6:
            raise ValueError("this ask was processed with a different reading")
        if decision["action"] == "ask":
            items = query_rows(f"SELECT ask_id FROM {database}.asks WHERE run_id = %(run)s LIMIT 1", {"run": decision["run_id"]})
            result = RunResult(decision["run_id"], decision["trace_id"], "ask", None, items[0]["ask_id"], None) if items else None
        elif decision["action"] == "start":
            items = query_rows(f"SELECT item_id FROM {database}.outbox WHERE run_id = %(run)s LIMIT 1", {"run": decision["run_id"]})
            result = RunResult(decision["run_id"], decision["trace_id"], "start", decision["start_date"], None, items[0]["item_id"]) if items else None
        else:
            result = RunResult(decision["run_id"], decision["trace_id"], "wait", None, None, None)
        if result is None:
            raise RuntimeError("the previous resumed run is incomplete and needs review")
    else:
        if ask["status"] == "answered":
            raise RuntimeError("the answered ask has no recorded resumed run")
        if llm is None and not settings().mistral_api_key:
            raise RuntimeError("MISTRAL_API_KEY is required to resume")
        _, plots = read_farm(farm_id)
        cell_id = next(int(plot["cell_id"]) for plot in plots if plot["plot_id"] == ask["plot_id"])
        soil = query_rows(f"SELECT wilting_point, field_capacity FROM {database}.cells FINAL WHERE cell_id = %(cell)s", {"cell": cell_id})[0]
        swi = volumetric_to_swi(value, float(soil["wilting_point"]), float(soil["field_capacity"]))
        if tracer is None:
            config = settings()
            if not (config.langfuse_public_key and config.langfuse_secret_key):
                raise RuntimeError("Langfuse public and secret keys are required to resume")
            tracer = LangfuseTracer(session_id=f"{farm_id}:{cutoff.isoformat()}", tags=(mode, "answer"))
        entry = progress.begin("timestral.anchored_forecast", "tool", None)
        forecast_run = forecast_cutoff(cutoff, model_size=model_size, cell_ids=sorted({int(plot["cell_id"]) for plot in plots}), overrides={cell_id: swi}, anchored_by=ask_id)
        progress.end(entry, {"reading_volumetric": value, "swi": round(swi, 3), "plot_id": ask["plot_id"], "forecast_run": forecast_run}, set_output=True)
        progress.end(entry)
        result = run_farm(farm_id, cutoff, mode=mode, llm=llm, tracer=tracer, model_size=model_size, reading=Reading(ask_id, cell_id, value, swi, forecast_run), language=language)
    if ask["status"] == "answered":
        return result
    # shortcut: the lock covers one process; add a shared lock when multiple writers are supported.
    insert_rows("asks", [answered_ask_row(ask, value, now_utc())])
    return result


def clear_inbox(farm_id: str) -> tuple[int, int]:
    database = settings().clickhouse_database
    now = now_utc()
    asks = [row for row in latest_rows("asks", "ask_id", f"plot_id IN (SELECT plot_id FROM {database}.plots FINAL WHERE farm_id = %(farm)s)", {"farm": farm_id}) if row["status"] == "open"]
    orders = [row for row in latest_rows("outbox", "item_id", "farm_id = %(farm)s", {"farm": farm_id}) if row["status"] == "pending"]
    if asks:
        insert_rows("asks", [expired_ask_row(row, now) for row in asks])
    if orders:
        insert_rows("outbox", [decided_outbox_row(row, "rejected", "cleared before the demo", now) for row in orders])
    return len(asks), len(orders)
