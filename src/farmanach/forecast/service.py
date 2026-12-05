from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

import numpy as np

from farmanach.config import settings
from farmanach.core.quantiles import QUANTILE_LEVELS, prob_below_many

BATCH_SIZE = 512
VARIABLE = "swi"


@lru_cache(maxsize=2)
def forecaster(model_size: str):
    from timestral import TimestralForecaster

    loaded = TimestralForecaster.from_pretrained(f"{settings().models_dir}/Timestral-{model_size}", device="cpu")
    levels = tuple(round(float(level), 2) for level in loaded.quantile_levels)
    if levels != QUANTILE_LEVELS:
        raise ValueError(f"Timestral-{model_size} returns quantile levels {levels}, expected {QUANTILE_LEVELS}")
    return loaded


def forecast_quantiles(contexts: np.ndarray, model_size: str, horizon: int = 14) -> np.ndarray:
    values = np.asarray(contexts, dtype=np.float32)
    model = forecaster(model_size)
    parts = [
        model.forecast(values[start:start + BATCH_SIZE], prediction_length=horizon).quantiles[:, 0].numpy()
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
