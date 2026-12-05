from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from farmanach.config import settings
from farmanach.core.decision import Action
from farmanach.core.round import farm_decision
from farmanach.core.runbook import load_runbook
from farmanach.core.table_run import plot_forecasts, read_farm
from farmanach.db import query_rows
from farmanach.forecast.service import forecast_cutoff, read_contexts

CONTEXT_DAYS = 730


@dataclass(frozen=True)
class Outcome:
    shift: float
    probability: float
    action: Action
    hinge_plot_id: str
    forecast_run: str


@dataclass(frozen=True)
class ReadingSensitivity:
    low: Outcome
    as_is: Outcome
    high: Outcome

    @property
    def could_change_action(self) -> bool:
        return len({self.low.action, self.as_is.action, self.high.action}) > 1


def outcome(shift: float, plots: Sequence[Mapping], p_by_cell: Mapping[int, Sequence[float]], reel_ha_per_day: float, ratio: float, review_days: int, forecast_run: str) -> Outcome:
    decision = farm_decision(plot_forecasts(plots, p_by_cell), reel_ha_per_day, ratio, band=0.0, review_days=review_days)
    return Outcome(shift, decision.probability, decision.action, decision.hinge_plot_id, forecast_run)


def run_probabilities(run_id: str) -> dict[int, list[float]]:
    rows = query_rows(
        f"SELECT cell_id, lead_day, p_below_trigger FROM {settings().clickhouse_database}.forecasts WHERE run_id = %(run)s ORDER BY cell_id, lead_day",
        {"run": run_id},
    )
    by_cell: dict[int, list[float]] = {}
    for row in rows:
        by_cell.setdefault(int(row["cell_id"]), []).append(float(row["p_below_trigger"]))
    return by_cell


def reading_sensitivity(farm_id: str, cutoff: date, model_size: str = "28M", delta: float | None = None) -> ReadingSensitivity:
    runbook = load_runbook()
    shift = runbook.reading_range_swi if delta is None else delta
    reel, plots = read_farm(farm_id)
    cells = sorted({plot["cell_id"] for plot in plots})
    cell_ids, contexts = read_contexts(cutoff, CONTEXT_DAYS, cells)
    if cell_ids != cells:
        raise ValueError(f"sim2_daily has no observation on {cutoff} for cells {sorted(set(cells) - set(cell_ids))}")
    now = {cell_id: float(contexts[position, -1]) for position, cell_id in enumerate(cell_ids)}
    outcomes = []
    for change in (-shift, 0.0, shift):
        run_id = forecast_cutoff(
            cutoff,
            model_size=model_size,
            cell_ids=cells,
            overrides={cell_id: value + change for cell_id, value in now.items()},
            anchored_by=f"what-if:{change:+.2f}",
        )
        outcomes.append(outcome(change, plots, run_probabilities(run_id), reel, runbook.cost_loss_ratio, runbook.review_days, run_id))
    return ReadingSensitivity(*outcomes)
