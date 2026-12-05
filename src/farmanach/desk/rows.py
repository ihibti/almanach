from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta

from farmanach.core.round import FarmDecision
from farmanach.core.table_run import table_rows
from farmanach.db import as_utc
from farmanach.desk.flow import Outcome, Step

SUMMARY_LEADS = (1, 3, 5, 7, 10, 14)
Q10, MEDIAN, Q90 = 2, 10, 18


def forecast_summary(quantile_rows: Sequence[Mapping], p_by_cell: Mapping[int, Sequence[float]]) -> dict:
    summary: dict[str, dict] = {}
    for row in quantile_rows:
        lead = int(row["lead_day"])
        if lead not in SUMMARY_LEADS:
            continue
        cell = summary.setdefault(str(row["cell_id"]), {"days_ahead": [], "q10": [], "median": [], "q90": [], "chance_below_trigger": []})
        quantiles = row["quantiles"]
        cell["days_ahead"].append(lead)
        cell["q10"].append(round(float(quantiles[Q10]), 3))
        cell["median"].append(round(float(quantiles[MEDIAN]), 3))
        cell["q90"].append(round(float(quantiles[Q90]), 3))
        cell["chance_below_trigger"].append(round(float(p_by_cell[int(row["cell_id"])][lead - 1]), 3))
    return summary


def round_plan(decision: FarmDecision, plots: Sequence[Mapping], reel_ha_per_day: float, cutoff: date) -> dict:
    position = decision.order.index(decision.hinge_plot_id)
    cell_of = {plot["plot_id"]: int(plot["cell_id"]) for plot in plots}
    start = cutoff + timedelta(days=1)
    return {
        "plots": len(plots),
        "area_ha": round(sum(float(plot["area_ha"]) for plot in plots), 1),
        "reel_ha_per_day": reel_ha_per_day,
        "days_to_finish": max(decision.offsets) + 1,
        "start_date_if_started": start.isoformat(),
        "first_plots": [{"plot_id": plot_id, "watered_on": (start + timedelta(days=offset)).isoformat()} for plot_id, offset in list(zip(decision.order, decision.offsets))[:3]],
        "last_plot": {"plot_id": decision.order[-1], "watered_on": (start + timedelta(days=decision.offsets[-1])).isoformat()},
        "hinge_plot_id": decision.hinge_plot_id,
        "hinge_cell_id": cell_of[decision.hinge_plot_id],
        "hinge_watered_on_day": decision.offsets[position] + 1,
        "hinge_chance_before_reached": round(decision.probability, 3),
    }


def output_rows(steps: Sequence[Step], run_id: str, trace_id: str, now: datetime) -> list[dict]:
    return [
        {
            "trace_id": trace_id,
            "run_id": run_id,
            "agent": step.agent,
            "step": number,
            "output": json.dumps(step.output, sort_keys=True),
            "model": step.model,
            "tokens_in": step.tokens_in,
            "tokens_out": step.tokens_out,
            "cost_usd": step.cost_usd if step.cost_usd is not None else float("nan"),
            "latency_ms": step.latency_ms,
            "at": now.replace(microsecond=0),
        }
        for number, step in enumerate(steps, start=1)
    ]


def decision_rows(run_id: str, farm_id: str, cutoff: date, rule: FarmDecision, outcome: Outcome, ratio: float, note: Mapping, mode: str, trace_id: str) -> list[dict]:
    rows = table_rows(run_id, farm_id, cutoff, replace(rule, action=outcome.action), ratio, note)
    return [{**row, "source": mode, "trace_id": trace_id, "hinge_factor": outcome.hinge_factor} for row in rows]


def ask_row(ask_id: str, run_id: str, plot_id: str, outcome: Outcome, now: datetime) -> dict:
    return {
        "ask_id": ask_id,
        "run_id": run_id,
        "plot_id": plot_id,
        "kind": outcome.ask_kind,
        "reason": outcome.reason,
        "status": "open",
        "asked_at": now.replace(microsecond=0),
        "value": None,
        "answered_at": None,
        "updated_at": now,
    }


def answered_ask_row(row: Mapping, value: float, now: datetime) -> dict:
    if row["status"] != "open":
        raise ValueError(f"ask {row['ask_id']} is already {row['status']}")
    updated = max(as_utc(now), as_utc(row["updated_at"]) + timedelta(milliseconds=1))
    return {**{key: as_utc(field) for key, field in row.items()}, "status": "answered", "value": value, "answered_at": now.replace(microsecond=0), "updated_at": updated}


def expired_ask_row(row: Mapping, now: datetime) -> dict:
    return {**{key: as_utc(field) for key, field in row.items()}, "status": "expired", "updated_at": now}


def outbox_row(item_id: str, run_id: str, farm_id: str, outcome: Outcome, plan: Mapping, trace_id: str, now: datetime) -> dict:
    payload = {
        "action": outcome.action,
        "title": (outcome.draft or {}).get("title", ""),
        "message": (outcome.draft or {}).get("message", ""),
        "reason": outcome.reason,
        "hinge_factor": outcome.hinge_factor,
        "start_date": plan["start_date_if_started"],
        "last_plot_watered_on": plan["last_plot"]["watered_on"],
        "rule_action": outcome.rule_action,
        "table_action": outcome.table_action,
        "differs_from_rule": outcome.differs_from_rule,
    }
    return {
        "item_id": item_id,
        "run_id": run_id,
        "farm_id": farm_id,
        "kind": "work_order",
        "payload": json.dumps(payload, sort_keys=True),
        "status": "pending",
        "decided_by": "",
        "decided_at": None,
        "trace_id": trace_id,
        "created_at": now.replace(microsecond=0),
        "updated_at": now,
    }
