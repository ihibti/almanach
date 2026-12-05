from __future__ import annotations

import os

import uuid
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

import numpy as np

from farmanach.config import settings
from farmanach.core.quantiles import QUANTILE_LEVELS, prob_below_many
from farmanach.core.runbook import load_runbook
from farmanach.db import insert_rows, query_rows
from farmanach.forecast.windows import left_pad

BATCH_SIZE = 512
VARIABLE = "swi"


def device() -> str:
    """`cpu` unless TIMESTRAL_DEVICE says otherwise (`cuda` on a machine with an NVIDIA GPU)."""
    return os.environ.get("TIMESTRAL_DEVICE", "cpu")


@lru_cache(maxsize=2)
def forecaster(model_size: str):
    from timestral import TimestralForecaster

    loaded = TimestralForecaster.from_pretrained(f"{settings().models_dir}/Timestral-{model_size}", device=device())
    levels = tuple(round(float(level), 2) for level in loaded.quantile_levels)
    if levels != QUANTILE_LEVELS:
        raise ValueError(f"Timestral-{model_size} returns quantile levels {levels}, expected {QUANTILE_LEVELS}")
    return loaded


def forecast_quantiles(contexts: np.ndarray, model_size: str, horizon: int = 14) -> np.ndarray:
    values = np.asarray(contexts, dtype=np.float32)
    model = forecaster(model_size)
    parts = [
        model.forecast(values[start:start + BATCH_SIZE], prediction_length=horizon).quantiles[:, 0].cpu().numpy()
        for start in range(0, len(values), BATCH_SIZE)
    ]
    return np.concatenate(parts)


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def forecast_rows(
    run_id: str,
    cell_ids: Sequence[int],
    cutoff: date,
    quantiles: np.ndarray,
    model_size: str,
    inputs: str,
    trigger_value: float,
    anchored_by: str = "",
    made_at: datetime | None = None,
) -> list[dict]:
    values = np.asarray(quantiles, dtype=np.float64)
    if values.ndim != 3 or values.shape[0] != len(cell_ids):
        raise ValueError(f"quantiles must have shape (cells, leads, 21); got {values.shape} for {len(cell_ids)} cells")
    probabilities = prob_below_many(values, trigger_value)
    stamp = made_at or utc_now()
    rows = []
    for index, cell_id in enumerate(cell_ids):
        for lead in range(values.shape[1]):
            rows.append(
                {
                    "run_id": run_id,
                    "cell_id": int(cell_id),
                    "variable": VARIABLE,
                    "cutoff": cutoff,
                    "target_date": cutoff + timedelta(days=lead + 1),
                    "lead_day": lead + 1,
                    "model_size": model_size,
                    "inputs": inputs,
                    "anchored_by": anchored_by,
                    "made_at": stamp,
                    "quantiles": [round(float(v), 5) for v in values[index, lead]],
                    "trigger_value": trigger_value,
                    "p_below_trigger": round(float(probabilities[index, lead]), 5),
                }
            )
    return rows


def contexts_from_rows(rows: Sequence[Mapping], cutoff: date, context_days: int) -> tuple[list[int], np.ndarray]:
    current = [row for row in rows if row["last_date"] == cutoff and len(row["series"]) <= context_days]
    cell_ids = [int(row["cell_id"]) for row in current]
    if not cell_ids:
        return [], np.empty((0, context_days), dtype=np.float32)
    return cell_ids, np.stack([left_pad(np.asarray(row["series"], dtype=np.float32), context_days) for row in current])


def apply_overrides(cell_ids: Sequence[int], contexts: np.ndarray, overrides: Mapping[int, float]) -> np.ndarray:
    unknown = sorted(set(overrides) - set(cell_ids))
    if unknown:
        raise ValueError(f"override for cells that have no context at this cutoff: {unknown}")
    adjusted = np.array(contexts, dtype=np.float32, copy=True)
    for position, cell_id in enumerate(cell_ids):
        if cell_id in overrides:
            adjusted[position, -1] = overrides[cell_id]
    return adjusted


def read_contexts(cutoff: date, context_days: int, cell_ids: Sequence[int] | None = None) -> tuple[list[int], np.ndarray]:
    database = settings().clickhouse_database
    cell_filter = "AND cell_id IN %(cells)s" if cell_ids else ""
    rows = query_rows(
        f"""
        SELECT cell_id, max(date) AS last_date, arrayMap(pair -> pair.2, arraySort(groupArray((date, swi)))) AS series
        FROM {database}.sim2_daily
        WHERE date > %(start)s AND date <= %(cutoff)s {cell_filter}
        GROUP BY cell_id
        ORDER BY cell_id
        """,
        {"start": cutoff - timedelta(days=context_days), "cutoff": cutoff, "cells": list(cell_ids or [])},
    )
    return contexts_from_rows(rows, cutoff, context_days)


def forecast_cutoff(
    cutoff: date,
    model_size: str = "5M",
    inputs: str = "history",
    horizon: int = 14,
    context_days: int = 730,
    cell_ids: Sequence[int] | None = None,
    overrides: Mapping[int, float] | None = None,
    anchored_by: str = "",
) -> str:
    if inputs != "history":
        raise ValueError(f"inputs {inputs!r} is not available yet; only 'history' is")
    ids, contexts = read_contexts(cutoff, context_days, cell_ids)
    if not ids:
        raise ValueError(f"sim2_daily has no cell with an observation on {cutoff}")
    contexts = apply_overrides(ids, contexts, overrides or {})
    quantiles = forecast_quantiles(contexts, model_size, horizon)
    run_id = f"{model_size}-{inputs}-{cutoff.isoformat()}-{uuid.uuid4().hex[:8]}"
    insert_rows("forecasts", forecast_rows(run_id, ids, cutoff, quantiles, model_size, inputs, load_runbook().trigger_swi, anchored_by))
    return run_id
