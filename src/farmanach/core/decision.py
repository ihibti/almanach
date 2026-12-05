from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

Action = Literal["start", "wait", "ask"]
EARLIEST_LEVEL = 0.10
MEDIAN_LEVEL = 0.50
LATEST_LEVEL = 0.90


@dataclass(frozen=True)
class CrossingRange:
    earliest: date | None
    median: date | None
    latest: date | None


def decide(probability: float, ratio: float, band: float = 0.15) -> Action:
    if not 0.0 <= probability <= 1.0:
        raise ValueError(f"probability must be between 0 and 1, got {probability}")
    if probability >= ratio + band:
        return "start"
    if probability <= ratio - band:
        return "wait"
    return "ask"


def first_lead_reaching(p_by_lead: Sequence[float], level: float) -> int | None:
    for lead, probability in enumerate(p_by_lead, start=1):
        if probability >= level:
            return lead
    return None


def crossing_date_range(cutoff: date, p_by_lead: Sequence[float]) -> CrossingRange:
    def day(level: float) -> date | None:
        lead = first_lead_reaching(p_by_lead, level)
        return None if lead is None else cutoff + timedelta(days=lead)

    return CrossingRange(earliest=day(EARLIEST_LEVEL), median=day(MEDIAN_LEVEL), latest=day(LATEST_LEVEL))
