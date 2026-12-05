from __future__ import annotations

from collections.abc import Sequence

import numpy as np

QUANTILE_LEVELS: tuple[float, ...] = (0.01, *(round(0.05 * i, 2) for i in range(1, 20)), 0.99)
FLOOR = 0.005
CEILING = 0.995


def prob_below_many(quantiles: np.ndarray, threshold: float) -> np.ndarray:
    values = np.asarray(quantiles, dtype=np.float64)
    if values.shape[-1] != len(QUANTILE_LEVELS):
        raise ValueError(f"expected {len(QUANTILE_LEVELS)} quantiles, got {values.shape[-1]}")
    if np.isnan(values).any():
        raise ValueError("quantiles contain NaN")
    ordered = np.maximum.accumulate(values, axis=-1)
    levels = np.asarray(QUANTILE_LEVELS)
    last = len(QUANTILE_LEVELS) - 1
    lower = (ordered <= threshold).sum(axis=-1) - 1
    upper = len(QUANTILE_LEVELS) - (ordered >= threshold).sum(axis=-1)
    lower_index = np.clip(lower, 0, last)
    upper_index = np.clip(upper, 0, last)
    value_lower = np.take_along_axis(ordered, lower_index[..., None], axis=-1)[..., 0]
    value_upper = np.take_along_axis(ordered, upper_index[..., None], axis=-1)[..., 0]
    span = value_upper - value_lower
    safe_span = np.where(span > 0, span, 1.0)
    fraction = np.where(span > 0, (threshold - value_lower) / safe_span, 0.5)
    inside = levels[lower_index] + (levels[upper_index] - levels[lower_index]) * fraction
    return np.where(lower < 0, FLOOR, np.where(upper > last, CEILING, inside))


def prob_below(quantiles: Sequence[float], threshold: float) -> float:
    return float(prob_below_many(np.asarray([list(quantiles)], dtype=np.float64), threshold)[0])
