from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def brier_skill(probabilities: Sequence[float], events: Sequence[float]) -> float | None:
    p, e = np.asarray(probabilities, dtype=np.float64), np.asarray(events, dtype=np.float64)
    if len(e) == 0:
        return None
    rate = e.mean()
    if rate in (0.0, 1.0):
        return None
    return float(1 - ((p - e) ** 2).mean() / (rate * (1 - rate)))


def decision_value(probabilities: Sequence[float], events: Sequence[float], ratio: float) -> float | None:
    p, e = np.asarray(probabilities, dtype=np.float64), np.asarray(events, dtype=np.float64)
    if len(e) == 0:
        return None
    rate = e.mean()
    if rate in (0.0, 1.0):
        return None
    expense = np.where(p > ratio, ratio, e).mean()
    reference = min(ratio, rate)
    return float((reference - expense) / (reference - ratio * rate))
