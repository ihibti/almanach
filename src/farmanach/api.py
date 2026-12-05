from __future__ import annotations

import uuid
from dataclasses import asdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from farmanach.config import settings
from farmanach.core.probe import volumetric_to_swi
from farmanach.core.round import farm_decision
from farmanach.core.runbook import load_runbook
from farmanach.core.sensitivity import reading_sensitivity, run_probabilities
from farmanach.core.table_run import plot_forecasts, read_farm
from farmanach.db import insert_rows, latest_rows, query_rows
from farmanach.desk import progress
from farmanach.desk import run as desk_run
from farmanach.forecast.service import forecast_cutoff
from farmanach.views import build_snapshot, decided_outbox_row, result_fields

app = FastAPI(title="Farmanach")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class Reading(BaseModel):
    farm_id: str
    cutoff: date
    cell_id: int
    value: float
    model_size: str = "28M"


Language = Literal["en", "fr"]


class RunRequest(BaseModel):
    farm_id: str
    cutoff: date
    mode: str = "agents"
    language: Language = "en"
    progress_id: str | None = None


class Answer(BaseModel):
    value: float
    language: Language = "en"
    progress_id: str | None = None


class OutboxDecision(BaseModel):
    status: str
    decided_by: str


def database() -> str:
    return settings().clickhouse_database


def bad_request(error: Exception) -> HTTPException:
    return HTTPException(status_code=422, detail=str(error))


def agent_entry(module: str, name: str):
    try:
        return getattr(__import__(module, fromlist=[name]), name)
    except (ImportError, AttributeError):
        return getattr(desk_run, name)


@app.get("/", response_class=HTMLResponse)
def console() -> str:
    return (Path(__file__).parent / "console.html").read_text(encoding="utf-8")


@app.get("/api/health")
def health() -> dict:
    return {"clickhouse": query_rows("SELECT version() AS version")[0]["version"], "database": database()}


@app.get("/api/snapshot")
def snapshot(farm_id: str, model_size: str = "28M") -> dict:
    db = database()
    farms = query_rows(f"SELECT farm_id, name, reel_ha_per_day, equipment_synthetic FROM {db}.farms FINAL WHERE farm_id = %(farm)s", {"farm": farm_id})
    if not farms:
        raise HTTPException(status_code=404, detail=f"unknown farm {farm_id!r}")
    plots = query_rows(f"SELECT plot_id, cell_id, area_ha FROM {db}.plots FINAL WHERE farm_id = %(farm)s", {"farm": farm_id})
    cell_ids = sorted({int(plot["cell_id"]) for plot in plots})
    cells = query_rows(f"SELECT cell_id, lambx, lamby, wilting_point, field_capacity FROM {db}.cells FINAL WHERE cell_id IN %(cells)s ORDER BY cell_id", {"cells": cell_ids})
    forecasts = query_rows(
        f"""
        SELECT cutoff, cell_id, lead_day, argMax(quantiles, made_at) AS quantiles
        FROM {db}.forecasts
        WHERE variable = 'swi' AND cell_id IN %(cells)s AND model_size = %(size)s AND inputs = 'history' AND anchored_by = ''
        GROUP BY cutoff, cell_id, lead_day
        ORDER BY cutoff, cell_id, lead_day
        """,
        {"cells": cell_ids, "size": model_size},
    )
    if not forecasts:
        raise HTTPException(status_code=404, detail=f"no {model_size} forecasts for farm {farm_id!r}")
    first, last = min(row["cutoff"] for row in forecasts), max(row["cutoff"] for row in forecasts)
    swi = query_rows(
        f"SELECT cell_id, date, swi FROM {db}.sim2_daily WHERE cell_id IN %(cells)s AND date >= %(first)s AND date <= addDays(toDate(%(last)s), 14)",
        {"cells": cell_ids, "first": first, "last": last},
    )
    decisions = query_rows(
        f"""
        SELECT cutoff, plot_id, argMax(action, made_at) AS action, argMax(probability, made_at) AS probability,
               argMax(watered_on, made_at) AS watered_on, argMax(run_id, made_at) AS run_id
        FROM {db}.decisions
        WHERE farm_id = %(farm)s AND source = 'table' AND JSONExtractString(inputs, 'model_size') = %(size)s
        GROUP BY cutoff, plot_id
        ORDER BY cutoff, plot_id
        """,
        {"farm": farm_id, "size": model_size},
    )
    return build_snapshot(farms[0], plots, cells, forecasts, swi, decisions)


NATIONAL_SQL = """
SELECT c.cell_id AS cell_id, round(c.lat, 3) AS lat, round(c.lon, 3) AS lon, c.region AS region,
       round(argMax(f.p_below_trigger, f.made_at), 3) AS p
FROM {db}.forecasts AS f
INNER JOIN (SELECT cell_id, lat, lon, region FROM {db}.cells FINAL) AS c ON c.cell_id = f.cell_id
WHERE f.variable = 'swi' AND f.inputs = 'history' AND f.anchored_by = '' AND f.model_size = %(size)s
  AND f.cutoff = %(cutoff)s AND f.lead_day = %(lead)s
GROUP BY c.cell_id, c.lat, c.lon, c.region
"""


@app.get("/api/national")
def national(cutoff: date, lead: int = 7, model_size: str = "5M") -> dict:
    """Stream A: every SIM2 cell's chance of being below the trigger `lead` days after `cutoff` (national sweep)."""
    rows = query_rows(NATIONAL_SQL.format(db=database()), {"size": model_size, "cutoff": cutoff, "lead": lead})
    if not rows:
        raise HTTPException(status_code=404, detail=f"no national {model_size} forecasts for {cutoff} at lead {lead}")
    ratio = load_runbook().cost_loss_ratio
    regions: dict[str, dict] = {}
    for row in rows:
        name = row["region"] or "hors régions"
        entry = regions.setdefault(name, {"region": name, "cells": 0, "at_risk": 0})
        entry["cells"] += 1
        entry["at_risk"] += int(row["p"] > ratio)
    return {
        "cutoff": cutoff.isoformat(),
        "lead_day": lead,
        "model_size": model_size,
        "cost_loss_ratio": ratio,
        "cells": [[row["cell_id"], float(row["lat"]), float(row["lon"]), round(float(row["p"]), 3)] for row in rows],
        "at_risk": sum(int(row["p"] > ratio) for row in rows),
        "regions": sorted(regions.values(), key=lambda entry: (-entry["at_risk"], entry["region"])),
    }


@app.get("/api/sensitivity")
def sensitivity(farm_id: str, cutoff: date, model_size: str = "28M") -> dict:
    try:
        result = reading_sensitivity(farm_id, cutoff, model_size=model_size)
    except ValueError as error:
        raise bad_request(error) from error
    return {"low": asdict(result.low), "as_is": asdict(result.as_is), "high": asdict(result.high), "could_change_action": result.could_change_action}


@app.post("/api/reading")
def reading(body: Reading) -> dict:
    runbook = load_runbook()
    try:
        reel, plots = read_farm(body.farm_id)
        cell_ids = sorted({int(plot["cell_id"]) for plot in plots})
        if body.cell_id not in cell_ids:
            raise ValueError(f"cell {body.cell_id} holds no plot of farm {body.farm_id!r}")
        soil = query_rows(f"SELECT wilting_point, field_capacity FROM {database()}.cells FINAL WHERE cell_id = %(cell)s", {"cell": body.cell_id})[0]
        swi = volumetric_to_swi(body.value, float(soil["wilting_point"]), float(soil["field_capacity"]))
        anchor = f"reading:{uuid.uuid4().hex[:12]}"
        run_id = forecast_cutoff(body.cutoff, model_size=body.model_size, cell_ids=cell_ids, overrides={body.cell_id: swi}, anchored_by=anchor)
        p_by_cell = run_probabilities(run_id)
        decision = farm_decision(plot_forecasts(plots, p_by_cell), reel, runbook.cost_loss_ratio, band=0.0, review_days=runbook.review_days)
    except ValueError as error:
        raise bad_request(error) from error
    return {
        "swi": round(swi, 4),
        "forecast_run": run_id,
        "anchored_by": anchor,
        "action": decision.action,
        "probability": round(decision.probability, 4),
        "hinge_plot_id": decision.hinge_plot_id,
        "risks": {plot_id: round(risk, 4) for plot_id, risk in decision.risks.items()},
        "p_by_cell": {str(cell_id): values for cell_id, values in p_by_cell.items()},
    }


@app.post("/api/runs")
def run(body: RunRequest) -> dict:
    run_farm = agent_entry("farmanach.agents.orchestrator", "run_farm")
    try:
        with progress.tracking(body.progress_id):
            result = result_fields(run_farm(body.farm_id, body.cutoff, mode=body.mode, language=body.language))
        return {**result, **(progress.snapshot(body.progress_id) if body.progress_id else {})}
    except ValueError as error:
        raise bad_request(error) from error


@app.post("/api/asks/{ask_id}/answer")
def answer(ask_id: str, body: Answer) -> dict:
    answer_ask = agent_entry("farmanach.agents.resume", "answer_ask")
    try:
        with progress.tracking(body.progress_id):
            result = result_fields(answer_ask(ask_id, body.value, language=body.language))
        return {**result, **(progress.snapshot(body.progress_id) if body.progress_id else {})}
    except ValueError as error:
        raise bad_request(error) from error


@app.get("/api/progress/{progress_id}")
def run_progress(progress_id: str) -> dict:
    return progress.snapshot(progress_id)


@app.get("/api/asks")
def asks(farm_id: str) -> list[dict]:
    where = f"plot_id IN (SELECT plot_id FROM {database()}.plots FINAL WHERE farm_id = %(farm)s)"
    return sorted(latest_rows("asks", "ask_id", where, {"farm": farm_id}), key=lambda row: row["asked_at"], reverse=True)[:50]


@app.get("/api/outbox")
def outbox(farm_id: str) -> list[dict]:
    return sorted(latest_rows("outbox", "item_id", "farm_id = %(farm)s", {"farm": farm_id}), key=lambda row: row["created_at"], reverse=True)[:50]


@app.post("/api/outbox/{item_id}")
def decide_outbox(item_id: str, body: OutboxDecision) -> dict:
    rows = latest_rows("outbox", "item_id", "item_id = %(item)s", {"item": item_id})
    if not rows:
        raise HTTPException(status_code=404, detail=f"unknown work order {item_id!r}")
    try:
        row = decided_outbox_row(rows[0], body.status, body.decided_by, datetime.now(timezone.utc))
    except ValueError as error:
        raise bad_request(error) from error
    insert_rows("outbox", [row])
    return {"item_id": item_id, "status": row["status"], "decided_by": row["decided_by"]}


@app.get("/api/backtest")
def backtest(season: int = 2025, model_size: str = "5M") -> list[dict]:
    return query_rows(
        f"SELECT lead_day, method, n, mae, coverage, onset_cases, onset_events, brier_skill, value FROM {database()}.backtest_scores FINAL "
        "WHERE season = %(season)s AND model_size = %(size)s ORDER BY lead_day, method",
        {"season": season, "size": model_size},
    )
