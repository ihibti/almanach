from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from farmanach.core.decision import MEDIAN_LEVEL, Action, decide, first_lead_reaching


@dataclass(frozen=True)
class PlotForecast:
    plot_id: str
    area_ha: float
    p_by_lead: tuple[float, ...]


@dataclass(frozen=True)
class FarmDecision:
    action: Action
    probability: float
    hinge_plot_id: str
    order: list[str]
    offsets: list[int]
    risks: dict[str, float]


def watering_offsets(areas_ha: Sequence[float], reel_ha_per_day: float) -> list[int]:
    if reel_ha_per_day <= 0:
        raise ValueError(f"reel capacity must be positive, got {reel_ha_per_day}")
    offsets, covered = [], 0.0
    for area in areas_ha:
        covered += area
        offsets.append(max(0, math.ceil(covered / reel_ha_per_day - 1e-9) - 1))
    return offsets


def watering_order(plots: Sequence[PlotForecast]) -> list[PlotForecast]:
    def key(plot: PlotForecast) -> tuple[float, float]:
        lead = first_lead_reaching(plot.p_by_lead, MEDIAN_LEVEL)
        return (math.inf if lead is None else lead, -plot.p_by_lead[-1])

    return sorted(plots, key=key)


def farm_decision(
    plots: Sequence[PlotForecast],
    reel_ha_per_day: float,
    ratio: float,
    band: float = 0.15,
    review_days: int = 3,
) -> FarmDecision:
    if not plots:
        raise ValueError("a farm decision needs at least one plot")
    ordered = watering_order(plots)
    offsets = watering_offsets([plot.area_ha for plot in ordered], reel_ha_per_day)
    risks = {}
    for plot, offset in zip(ordered, offsets):
        reached_on_lead = min(len(plot.p_by_lead), review_days + 1 + offset)
        risks[plot.plot_id] = max(plot.p_by_lead[:reached_on_lead])
    hinge = max(ordered, key=lambda plot: risks[plot.plot_id])
    probability = risks[hinge.plot_id]
    return FarmDecision(
        action=decide(probability, ratio, band),
        probability=probability,
        hinge_plot_id=hinge.plot_id,
        order=[plot.plot_id for plot in ordered],
        offsets=offsets,
        risks=risks,
    )
