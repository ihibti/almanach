from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "runbook" / "maize_irrigation.toml"


@dataclass(frozen=True)
class Runbook:
    trigger_swi: float
    pass_cost_eur_ha: float
    pass_loss_eur_ha: float
    band: float
    review_days: int
    reading_range_swi: float
    critical_window: str
    sources: dict[str, str]
    notes: dict[str, str]

    @property
    def cost_loss_ratio(self) -> float:
        return cost_loss_ratio(self.pass_cost_eur_ha, self.pass_loss_eur_ha)


def cost_loss_ratio(cost: float, loss: float) -> float:
    if cost <= 0 or loss <= 0:
        raise ValueError(f"cost and loss must be positive, got {cost} and {loss}")
    return cost / loss


def load_runbook(path: str | Path | None = None) -> Runbook:
    with Path(path or DEFAULT_PATH).open("rb") as handle:
        raw = tomllib.load(handle)
    return Runbook(
        trigger_swi=float(raw["trigger_swi"]["value"]),
        pass_cost_eur_ha=float(raw["pass_cost_eur_ha"]["value"]),
        pass_loss_eur_ha=float(raw["pass_loss_eur_ha"]["value"]),
        band=float(raw["band"]["value"]),
        review_days=int(raw["review_days"]["value"]),
        reading_range_swi=float(raw["reading_range_swi"]["value"]),
        critical_window=str(raw["critical_window"]["value"]),
        sources={key: entry.get("source", "") for key, entry in raw.items()},
        notes={key: entry.get("note", "") for key, entry in raw.items()},
    )
