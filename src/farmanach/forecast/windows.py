from __future__ import annotations

import numpy as np


def left_pad(series: np.ndarray, length: int) -> np.ndarray:
    values = np.asarray(series, dtype=np.float32)
    if len(values) >= length:
        return values[len(values) - length:]
    return np.concatenate([np.full(length - len(values), np.nan, dtype=np.float32), values])
