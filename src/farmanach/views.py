from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta

from farmanach.db import as_utc

HORIZON = 14
OUTBOX_DECISIONS = ("approved", "rejected")


def iso(value: date | str) -> str:
    return value if isinstance(value, str) else value.isoformat()


def build_snapshot(
    farm: Mapping,
    plots: Sequence[Mapping],
    cells: Sequence[Mapping],
    forecast_rows: Sequence[Mapping],
    swi_rows: Sequence[Mapping],
    decision_rows: Sequence[Mapping],
) -> dict:
    swi = {(int(row["cell_id"]), iso(row["date"])): float(row["swi"]) for row in swi_rows}
    runs: dict[str, dict[str, dict]] = {}
    for row in forecast_rows:
        cell = runs.setdefault(iso(row["cutoff"]), {}).setdefault(str(row["cell_id"]), {"q": [None] * HORIZON})
        cell["q"][int(row["lead_day"]) - 1] = [round(float(value), 4) for value in row["quantiles"]]
    for cutoff, by_cell in runs.items():
        day = date.fromisoformat(cutoff)
        for cell_id, cell in by_cell.items():
            cell["obs"] = swi.get((int(cell_id), cutoff))
            cell["actual"] = [swi.get((int(cell_id), (day + timedelta(days=lead)).isoformat())) for lead in range(1, HORIZON + 1)]
    expect: dict[str, dict] = {}
    for row in decision_rows:
        entry = expect.setdefault(iso(row["cutoff"]), {"action": row["action"], "probability": 0.0, "watered": {}, "run_id": row.get("run_id", "")})
        entry["probability"] = max(entry["probability"], float(row["probability"]))
        if row.get("watered_on"):
            entry["watered"][row["plot_id"]] = iso(row["watered_on"])
    return {
        "farm": {"id": farm["farm_id"], "reel": float(farm["reel_ha_per_day"]), "name": farm.get("name", ""), "equipment_synthetic": bool(farm.get("equipment_synthetic", 1))},
        "cells": [{"id": str(c["cell_id"]), "lambx": c["lambx"], "lamby": c["lamby"], "wp": float(c["wilting_point"]), "fc": float(c["field_capacity"])} for c in cells],
        "plots": [{"id": p["plot_id"], "cell": str(p["cell_id"]), "area": float(p["area_ha"])} for p in sorted(plots, key=lambda p: p["plot_id"])],
        "dates": sorted(runs),
        "runs": runs,
        "expect": expect,
    }


def decided_outbox_row(row: Mapping, status: str, decided_by: str, now: datetime) -> dict:
    if status not in OUTBOX_DECISIONS:
        raise ValueError(f"status must be one of {OUTBOX_DECISIONS}, got {status!r}")
    if not decided_by.strip():
        raise ValueError("decided_by must name the person who decided")
    if row["status"] != "pending":
        raise ValueError(f"work order {row['item_id']} is already {row['status']}")
    return {**{key: as_utc(field) for key, field in row.items()}, "status": status, "decided_by": decided_by.strip(), "decided_at": now.replace(microsecond=0), "updated_at": now}


def result_fields(result: object) -> dict:
    names = ("run_id", "trace_id", "action", "start_date", "ask_id", "outbox_id", "trace_url", "reason", "hinge_factor", "title", "message", "rule_action", "table_action", "farm_chance", "cost_loss_ratio", "cost_usd", "seconds")
    source = result if isinstance(result, Mapping) else {name: getattr(result, name, None) for name in names}
    return {name: (iso(source[name]) if isinstance(source.get(name), date) else source.get(name)) for name in names}
