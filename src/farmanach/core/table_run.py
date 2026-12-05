from __future__ import annotations

import json
import uuid
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Literal

from farmanach.config import settings
from farmanach.core.round import FarmDecision, PlotForecast, farm_decision
from farmanach.core.runbook import Runbook, load_runbook
from farmanach.db import insert_rows, query_rows

HORIZON = 14


def plot_forecasts(plots: Sequence[Mapping], p_by_cell: Mapping[int, Sequence[float]]) -> list[PlotForecast]:
    missing = sorted({plot["cell_id"] for plot in plots} - set(p_by_cell))
    if missing:
        raise ValueError(f"no forecast for cells {missing}")
    return [PlotForecast(plot["plot_id"], float(plot["area_ha"]), tuple(p_by_cell[plot["cell_id"]])) for plot in plots]


def table_rows(
    run_id: str,
    farm_id: str,
    cutoff: date,
    decision: FarmDecision,
    ratio: float,
    inputs_note: Mapping,
) -> list[dict]:
    hinge_day = decision.offsets[decision.order.index(decision.hinge_plot_id)] + 1
    hinge_factor = (
        f"plot {decision.hinge_plot_id}, watered on day {hinge_day} of the round, has a "
        f"{decision.probability:.0%} chance of falling below the trigger before the reel reaches it"
    )
    rows = []
    for plot_id, offset in zip(decision.order, decision.offsets):
        rows.append(
            {
                "run_id": run_id,
                "farm_id": farm_id,
                "plot_id": plot_id,
                "cutoff": cutoff,
                "action": decision.action,
                "start_date": cutoff + timedelta(days=1) if decision.action == "start" else None,
                "watered_on": cutoff + timedelta(days=1 + offset) if decision.action == "start" else None,
                "probability": round(decision.risks[plot_id], 5),
                "cost_loss_ratio": ratio,
                "hinge_factor": hinge_factor,
                "inputs": json.dumps(dict(inputs_note), sort_keys=True),
                "source": "table",
                "trace_id": "",
            }
        )
    return rows


def hindsight_from_realized(
    plots: Sequence[Mapping],
    realized_by_cell: Mapping[int, Sequence[float]],
    reel_ha_per_day: float,
    runbook: Runbook,
) -> Literal["start", "wait"]:
    crossed = {cell_id: [1.0 if value <= runbook.trigger_swi else 0.0 for value in values] for cell_id, values in realized_by_cell.items()}
    decision = farm_decision(plot_forecasts(plots, crossed), reel_ha_per_day, runbook.cost_loss_ratio, band=0.0, review_days=runbook.review_days)
    return "start" if decision.action == "start" else "wait"


def read_farm(farm_id: str) -> tuple[float, list[dict]]:
    database = settings().clickhouse_database
    farms = query_rows(f"SELECT reel_ha_per_day FROM {database}.farms FINAL WHERE farm_id = %(farm)s", {"farm": farm_id})
    if not farms:
        raise ValueError(f"unknown farm {farm_id!r}")
    plots = query_rows(f"SELECT plot_id, cell_id, area_ha FROM {database}.plots FINAL WHERE farm_id = %(farm)s ORDER BY plot_id", {"farm": farm_id})
    if not plots:
        raise ValueError(f"farm {farm_id!r} has no plots")
    return float(farms[0]["reel_ha_per_day"]), plots


def read_probabilities(cell_ids: Sequence[int], cutoff: date, model_size: str, inputs: str) -> tuple[dict[int, list[float]], list[str]]:
    database = settings().clickhouse_database
    rows = query_rows(
        f"""
        SELECT cell_id, lead_day, argMax(p_below_trigger, made_at) AS p, argMax(run_id, made_at) AS forecast_run
        FROM {database}.forecasts
        WHERE variable = 'swi' AND cutoff = %(cutoff)s AND model_size = %(size)s AND inputs = %(inputs)s
          AND anchored_by = '' AND cell_id IN %(cells)s
        GROUP BY cell_id, lead_day
        ORDER BY cell_id, lead_day
        """,
        {"cutoff": cutoff, "size": model_size, "inputs": inputs, "cells": list(cell_ids)},
    )
    by_cell: dict[int, list[float]] = {}
    for row in rows:
        by_cell.setdefault(int(row["cell_id"]), []).append(float(row["p"]))
    return by_cell, sorted({row["forecast_run"] for row in rows})


def table_decision_rows(farm_id: str, cutoff: date, model_size: str, inputs: str, run_id: str) -> list[dict]:
    runbook = load_runbook()
    reel, plots = read_farm(farm_id)
    p_by_cell, forecast_runs = read_probabilities(sorted({plot["cell_id"] for plot in plots}), cutoff, model_size, inputs)
    decision = farm_decision(plot_forecasts(plots, p_by_cell), reel, runbook.cost_loss_ratio, runbook.band, runbook.review_days)
    note = {"model_size": model_size, "inputs": inputs, "forecast_runs": forecast_runs, "reel_ha_per_day": reel, "band": runbook.band, "review_days": runbook.review_days, "trigger_swi": runbook.trigger_swi}
    return table_rows(run_id, farm_id, cutoff, decision, runbook.cost_loss_ratio, note)


def run_table(farm_id: str, cutoff: date, model_size: str = "5M", inputs: str = "history") -> str:
    run_id = f"table-{model_size}-{cutoff.isoformat()}-{uuid.uuid4().hex[:8]}"
    insert_rows("decisions", table_decision_rows(farm_id, cutoff, model_size, inputs, run_id))
    return run_id


def hindsight_action(farm_id: str, cutoff: date) -> Literal["start", "wait"]:
    database = settings().clickhouse_database
    runbook = load_runbook()
    reel, plots = read_farm(farm_id)
    rows = query_rows(
        f"""
        SELECT cell_id, arrayMap(pair -> pair.2, arraySort(groupArray((date, swi)))) AS series
        FROM {database}.sim2_daily
        WHERE date > %(cutoff)s AND date <= %(last)s AND cell_id IN %(cells)s
        GROUP BY cell_id
        """,
        {"cutoff": cutoff, "last": cutoff + timedelta(days=HORIZON), "cells": sorted({plot["cell_id"] for plot in plots})},
    )
    realized = {int(row["cell_id"]): list(row["series"]) for row in rows}
    short = sorted(cell_id for cell_id, values in realized.items() if len(values) < HORIZON)
    if short or len(realized) < len({plot["cell_id"] for plot in plots}):
        raise ValueError(f"not enough observations after {cutoff} to judge in hindsight")
    return hindsight_from_realized(plots, realized, reel, runbook)
