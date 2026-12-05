"""Tools for the grower's chat agent, served over MCP (streamable HTTP).

LibreChat's Farmanach agent calls these to read what the page shows, and more: any replayed date, any
sector, the 14-day forecast, what a probe reading would change, the national map, the backtest, the asks and
work orders. One tool writes (approving or rejecting a work order) and refuses unless the grower confirmed.

Mounted by ``farmanach.api`` at ``/mcp/``. Every tool returns small, rounded JSON in percent so the agent
can quote it without arithmetic. Sector names follow the page (``front/src/data/farm.ts``, ``sectorNames``).
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import Field

from farmanach.config import settings
from farmanach.core.decision import EARLIEST_LEVEL, LATEST_LEVEL, MEDIAN_LEVEL, first_lead_reaching
from farmanach.core.probe import MAX_READING, MIN_READING, volumetric_to_swi
from farmanach.core.quantiles import prob_below
from farmanach.core.round import FarmDecision, farm_decision
from farmanach.core.runbook import Runbook, load_runbook
from farmanach.core.table_run import plot_forecasts
from farmanach.db import insert_rows, latest_rows, query_rows
from farmanach.views import decided_outbox_row

DEFAULT_FARM = "demo-mont-de-marsan"
MODEL_SIZE = "28M"
HORIZON = 14
# Positions of the 10 %, 50 % and 90 % levels in core.quantiles.QUANTILE_LEVELS.
P10, P50, P90 = 2, 10, 18
DEMO_DATES = ("2025-06-18", "2025-06-20")
ACTION_LABELS = {"start": "commencer l’arrosage", "wait": "attendre", "ask": "relevé de sonde demandé avant de décider"}

INSTRUCTIONS = """\
Farmanach reads a maize farm's irrigation data from ClickHouse: SIM2 soil water (Météo-France), Timestral
14-day forecasts (21 quantiles), and the reference decision rule. All water values are "eau disponible" in
percent (0 % = wilting point, 100 % = field capacity); irrigation is due below 45 %. Risks are percent.

Every tool takes `cutoff`, the replayed date (YYYY-MM-DD): use the date given in your instructions unless the
grower names another. `farm_id` defaults to the demo farm. Sectors are named as on the page ("nord",
"nord-est", ...); a sector is one SIM2 cell, so its plots share one forecast.

Decision rule: risk = chance that the most exposed plot drops below 45 % before the reel reaches it.
Wait at 1 % or less, ask for a probe reading between 1 % and 31 %, start at 31 % or more; once a reading is
in, start at 16 % (the break-even: a pass costs 40 €/ha and protects 250 €/ha).

Tools: farm_overview (farm, sectors, dates, rules), decision (today's call, plot by plot), sector_forecast
(14 days for one sector, or all sectors), probe_reading_effect (which reading flips the decision, and what a
given reading changes), national_risk, backtest, open_asks, work_orders. decide_work_order writes: call it
only after the grower explicitly said yes in the chat to approving or rejecting that exact work order.
"""

READ = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False)

server = MCPServer(name="farmanach", title="Farmanach", instructions=INSTRUCTIONS)

Cutoff = Annotated[date, Field(description="Replayed date, YYYY-MM-DD (the page's date unless the grower names another).")]
FarmId = Annotated[str, Field(description="Farm id; the demo farm by default.")]
SectorName = Annotated[str | None, Field(description="Sector name as on the page (nord, nord-est, nord-ouest, sud...) or its SIM2 cell id.")]


# ---------------------------------------------------------------- helpers


def pct(value: float | None, digits: int = 1) -> float | None:
    return None if value is None else round(float(value) * 100, digits)


def short_plot(plot_id: str) -> str:
    """The page shows RPG ids without their year prefix: 2023-9492940 -> 9492940."""
    return plot_id.split("-", 1)[1] if plot_id[:4].isdigit() and "-" in plot_id else plot_id


def sector_names(cells: Sequence[Mapping]) -> dict[int, str]:
    """Port of the page's sectorNames: name each cell from its position against the middle of the farm."""
    if len(cells) == 1:
        return {int(cells[0]["cell_id"]): "Secteur unique"}
    xs = [float(cell["lambx"]) for cell in cells]
    ys = [float(cell["lamby"]) for cell in cells]

    def mid(values: list[float]) -> float:
        return (min(values) + max(values)) / 2

    def span(values: list[float]) -> float:
        return max(1.0, max(values) - min(values))

    names: dict[int, str] = {}
    seen: dict[str, int] = {}
    for cell in cells:
        dx = (float(cell["lambx"]) - mid(xs)) / span(xs)
        dy = (float(cell["lamby"]) - mid(ys)) / span(ys)
        ns = "nord" if dy > 0.2 else "sud" if dy < -0.2 else ""
        ew = "est" if dx > 0.2 else "ouest" if dx < -0.2 else ""
        base = "Secteur " + ("-".join(part for part in (ns, ew) if part) or "centre")
        seen[base] = seen.get(base, 0) + 1
        names[int(cell["cell_id"])] = f"{base} {seen[base]}" if seen[base] > 1 else base
    return names


def normalise(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower().strip()
    plain = plain.removeprefix("secteur").strip()
    return "-".join(plain.replace("_", " ").replace("-", " ").split())


def reading_from_swi(swi: float, wilting_point: float, field_capacity: float) -> float:
    """Inverse of core.probe.volumetric_to_swi: available water -> volumetric reading (fraction)."""
    return wilting_point + swi * (field_capacity - wilting_point)


def zone(probability: float, runbook: Runbook, settled: bool = False) -> str:
    ratio = runbook.cost_loss_ratio
    if settled:
        return "start" if probability >= ratio else "wait"
    if probability >= ratio + runbook.band:
        return "start"
    return "wait" if probability <= ratio - runbook.band else "ask"


def wettest_start(starts: Callable[[float], bool], low: float, high: float) -> float | None:
    """Wettest reading, on the page's 0.1-point grid, that still starts the round.

    A drier reading only raises the risk, so `starts` is monotonic: bisect instead of stepping down.
    """
    lo, hi = round(low * 1000), round(high * 1000)
    if starts(hi / 1000):
        return hi / 1000
    if not starts(lo / 1000):
        return None
    while hi - lo > 1:  # starts(lo) and not starts(hi)
        middle = (lo + hi) // 2
        if starts(middle / 1000):
            lo = middle
        else:
            hi = middle
    return lo / 1000


def crossing(cutoff: date, p_by_lead: Sequence[float]) -> dict[str, str | None]:
    def day(level: float) -> str | None:
        lead = first_lead_reaching(p_by_lead, level)
        return None if lead is None else (cutoff + timedelta(days=lead)).isoformat()

    return {"one_in_ten": day(EARLIEST_LEVEL), "even_odds": day(MEDIAN_LEVEL), "nine_in_ten": day(LATEST_LEVEL)}


# ---------------------------------------------------------------- reading ClickHouse


@dataclass(frozen=True)
class Sector:
    cell_id: int
    name: str
    wilting_point: float
    field_capacity: float
    plots: tuple[dict, ...]

    @property
    def area(self) -> float:
        return sum(float(plot["area_ha"]) for plot in self.plots)


@dataclass(frozen=True)
class Farm:
    farm_id: str
    name: str
    reel_ha_per_day: float
    plots: list[dict]
    sectors: list[Sector]

    def sector(self, wanted: str | int | None) -> Sector:
        if wanted is None or str(wanted).strip() == "":
            raise ValueError("name a sector")
        text = str(wanted).strip()
        if text.isdigit():
            for sector in self.sectors:
                if sector.cell_id == int(text):
                    return sector
        key = normalise(text)
        for sector in self.sectors:
            if normalise(sector.name) == key:
                return sector
        names = ", ".join(sector.name for sector in self.sectors)
        raise ValueError(f"unknown sector {text!r}; this farm has: {names}")

    def sector_of(self, plot_id: str) -> Sector:
        return next(sector for sector in self.sectors if any(plot["plot_id"] == plot_id for plot in sector.plots))


def database() -> str:
    return settings().clickhouse_database


def read_farm_context(farm_id: str) -> Farm:
    db = database()
    farms = query_rows(f"SELECT farm_id, name, reel_ha_per_day FROM {db}.farms FINAL WHERE farm_id = %(farm)s", {"farm": farm_id})
    if not farms:
        raise ValueError(f"unknown farm {farm_id!r}")
    plots = query_rows(f"SELECT plot_id, cell_id, area_ha FROM {db}.plots FINAL WHERE farm_id = %(farm)s ORDER BY plot_id", {"farm": farm_id})
    if not plots:
        raise ValueError(f"farm {farm_id!r} has no plots")
    cell_ids = sorted({int(plot["cell_id"]) for plot in plots})
    cells = query_rows(
        f"SELECT cell_id, lambx, lamby, wilting_point, field_capacity FROM {db}.cells FINAL WHERE cell_id IN %(cells)s ORDER BY cell_id",
        {"cells": cell_ids},
    )
    names = sector_names(cells)
    sectors = [
        Sector(
            cell_id=int(cell["cell_id"]),
            name=names[int(cell["cell_id"])],
            wilting_point=float(cell["wilting_point"]),
            field_capacity=float(cell["field_capacity"]),
            plots=tuple(plot for plot in plots if int(plot["cell_id"]) == int(cell["cell_id"])),
        )
        for cell in cells
    ]
    sectors.sort(key=lambda sector: -sector.area)
    return Farm(farm_id, str(farms[0]["name"]), float(farms[0]["reel_ha_per_day"]), plots, sectors)


def read_forecast(cell_ids: Sequence[int], cutoff: date) -> dict[int, list[list[float]]]:
    """Latest unanchored 28M quantiles per cell and lead day, as on the page."""
    rows = query_rows(
        f"""
        SELECT cell_id, lead_day, argMax(quantiles, made_at) AS quantiles
        FROM {database()}.forecasts
        WHERE variable = 'swi' AND cutoff = %(cutoff)s AND model_size = %(size)s AND inputs = 'history'
          AND anchored_by = '' AND cell_id IN %(cells)s
        GROUP BY cell_id, lead_day
        ORDER BY cell_id, lead_day
        """,
        {"cutoff": cutoff, "size": MODEL_SIZE, "cells": list(cell_ids)},
    )
    by_cell: dict[int, list[list[float]]] = {}
    for row in rows:
        by_cell.setdefault(int(row["cell_id"]), []).append([float(value) for value in row["quantiles"]])
    missing = sorted(set(cell_ids) - {cell for cell, days in by_cell.items() if len(days) == HORIZON})
    if missing:
        raise ValueError(f"no complete {MODEL_SIZE} forecast on {cutoff} for cells {missing}; call farm_overview for the dates available")
    return by_cell


def read_observed(cell_ids: Sequence[int], first: date, last: date) -> dict[tuple[int, date], float]:
    rows = query_rows(
        f"SELECT cell_id, date, swi FROM {database()}.sim2_daily WHERE cell_id IN %(cells)s AND date >= %(first)s AND date <= %(last)s",
        {"cells": list(cell_ids), "first": first, "last": last},
    )
    return {(int(row["cell_id"]), row["date"]): float(row["swi"]) for row in rows}


def read_cutoffs(cell_ids: Sequence[int]) -> list[date]:
    rows = query_rows(
        f"""
        SELECT cutoff FROM {database()}.forecasts
        WHERE variable = 'swi' AND model_size = %(size)s AND inputs = 'history' AND anchored_by = '' AND cell_id IN %(cells)s
        GROUP BY cutoff HAVING uniqExact(cell_id, lead_day) = %(complete)s ORDER BY cutoff
        """,
        {"size": MODEL_SIZE, "cells": list(cell_ids), "complete": len(cell_ids) * HORIZON},
    )
    return [row["cutoff"] for row in rows]


def chances(quantiles_by_cell: Mapping[int, Sequence[Sequence[float]]], trigger: float, shifts: Mapping[int, float] | None = None) -> dict[int, list[float]]:
    shifts = shifts or {}
    return {
        cell: [prob_below([value + shifts.get(cell, 0.0) for value in day], trigger) for day in days]
        for cell, days in quantiles_by_cell.items()
    }


def decide_farm(farm: Farm, p_by_cell: Mapping[int, Sequence[float]], runbook: Runbook, band: float) -> FarmDecision:
    return farm_decision(plot_forecasts(farm.plots, p_by_cell), farm.reel_ha_per_day, runbook.cost_loss_ratio, band, runbook.review_days)


# ---------------------------------------------------------------- tools (plain functions, registered below)


def farm_overview(farm_id: FarmId = DEFAULT_FARM) -> dict[str, Any]:
    """The farm: name, reel capacity, sectors with their plots and soil, the replayable dates and the decision rules."""
    farm = read_farm_context(farm_id)
    runbook = load_runbook()
    dates = read_cutoffs([sector.cell_id for sector in farm.sectors])
    ratio = runbook.cost_loss_ratio
    return {
        "farm_id": farm.farm_id,
        "name": farm.name,
        "plots": len(farm.plots),
        "area_ha": round(sum(float(plot["area_ha"]) for plot in farm.plots), 2),
        "reel_ha_per_day": farm.reel_ha_per_day,
        "reel_is_synthetic": True,
        "sectors": [
            {
                "sector": sector.name,
                "cell_id": sector.cell_id,
                "plots": len(sector.plots),
                "area_ha": round(sector.area, 2),
                "wilting_point_pct_volume": pct(sector.wilting_point),
                "field_capacity_pct_volume": pct(sector.field_capacity),
            }
            for sector in farm.sectors
        ],
        "dates": {
            "first": dates[0].isoformat() if dates else None,
            "last": dates[-1].isoformat() if dates else None,
            "count": len(dates),
            "all": [day.isoformat() for day in dates],
            "demo": list(DEMO_DATES),
        },
        "rules": {
            "irrigate_below_water_pct": pct(runbook.trigger_swi),
            "break_even_risk_pct": pct(ratio),
            "wait_at_or_below_risk_pct": pct(max(0.0, ratio - runbook.band)),
            "start_at_or_above_risk_pct": pct(ratio + runbook.band),
            "pass_cost_eur_ha": runbook.pass_cost_eur_ha,
            "pass_protects_eur_ha": runbook.pass_loss_eur_ha,
            "review_after_days": runbook.review_days,
            "critical_window": runbook.critical_window,
        },
    }


def decision(cutoff: Cutoff, farm_id: FarmId = DEFAULT_FARM) -> dict[str, Any]:
    """Today's reference decision (start, wait or ask for a probe reading) with the risk, the most exposed plot, and every plot in the reel's order with its risk and the day the reel would finish it."""
    farm = read_farm_context(farm_id)
    runbook = load_runbook()
    cells = [sector.cell_id for sector in farm.sectors]
    quantiles = read_forecast(cells, cutoff)
    observed = read_observed(cells, cutoff, cutoff)
    result = decide_farm(farm, chances(quantiles, runbook.trigger_swi), runbook, runbook.band)
    hinge_sector = farm.sector_of(result.hinge_plot_id)
    area = {plot["plot_id"]: float(plot["area_ha"]) for plot in farm.plots}
    duration = max(result.offsets) + 1
    return {
        "cutoff": cutoff.isoformat(),
        "action": result.action,
        "action_label": ACTION_LABELS[result.action],
        "risk_pct": pct(result.probability),
        "most_exposed_plot": short_plot(result.hinge_plot_id),
        "most_exposed_sector": hinge_sector.name,
        "start_date": (cutoff + timedelta(days=1)).isoformat() if result.action == "start" else None,
        "review_date": (cutoff + timedelta(days=runbook.review_days)).isoformat() if result.action == "wait" else None,
        "round_days": duration,
        "round_cost_eur": round(sum(area.values()) * runbook.pass_cost_eur_ha),
        "water_today_pct": {sector.name: pct(observed.get((sector.cell_id, cutoff))) for sector in farm.sectors},
        "plots_in_reel_order": [
            {
                "order": position + 1,
                "plot": short_plot(plot_id),
                "sector": farm.sector_of(plot_id).name,
                "area_ha": round(area[plot_id], 2),
                "risk_before_reel_pct": pct(result.risks[plot_id]),
                "finished_on_if_started_tomorrow": (cutoff + timedelta(days=1 + offset)).isoformat(),
            }
            for position, (plot_id, offset) in enumerate(zip(result.order, result.offsets))
        ],
        "note": "Risk = chance the plot drops below 45 % available water before the reel reaches it. Finish dates assume the round starts the day after cutoff.",
    }


def sector_forecast(
    cutoff: Cutoff,
    sector: SectorName = None,
    include_actual: Annotated[bool, Field(description="Also return what SIM2 measured afterwards. That was not known on the cutoff date: say so when you use it.")] = False,
    farm_id: FarmId = DEFAULT_FARM,
) -> dict[str, Any]:
    """The 14-day forecast of available water for one sector (median, 10-90 % range, chance of being below 45 % each day, crossing dates), or a compact view of every sector when no sector is named."""
    farm = read_farm_context(farm_id)
    runbook = load_runbook()
    chosen = [farm.sector(sector)] if sector else farm.sectors
    cells = [item.cell_id for item in chosen]
    quantiles = read_forecast(cells, cutoff)
    p_by_cell = chances(quantiles, runbook.trigger_swi)
    observed = read_observed(cells, cutoff, cutoff + timedelta(days=HORIZON if include_actual else 0))
    days = [cutoff + timedelta(days=lead) for lead in range(1, HORIZON + 1)]

    def detail(item: Sector) -> dict[str, Any]:
        rows = []
        for lead, day in enumerate(days):
            q = quantiles[item.cell_id][lead]
            row = {
                "date": day.isoformat(),
                "water_pct": pct(q[P50]),
                "low_pct": pct(q[P10]),
                "high_pct": pct(q[P90]),
                "below_45_pct": pct(p_by_cell[item.cell_id][lead]),
            }
            if include_actual:
                row["actual_water_pct"] = pct(observed.get((item.cell_id, day)))
            rows.append(row)
        return {
            "sector": item.name,
            "cell_id": item.cell_id,
            "plots": len(item.plots),
            "area_ha": round(item.area, 2),
            "water_today_pct": pct(observed.get((item.cell_id, cutoff))),
            "below_45_from": crossing(cutoff, p_by_cell[item.cell_id]),
            "days": rows,
        }

    if sector:
        return {
            "cutoff": cutoff.isoformat(),
            **detail(chosen[0]),
            "note": "low/high: 8 chances in 10 the value falls between them. below_45_from: first day the chance of being below 45 % reaches 1 in 10, even odds, 9 in 10.",
        }
    return {
        "cutoff": cutoff.isoformat(),
        "sectors": [
            {
                "sector": item.name,
                "water_today_pct": pct(observed.get((item.cell_id, cutoff))),
                "below_45_from": crossing(cutoff, p_by_cell[item.cell_id]),
                "water_pct_by_day": [pct(quantiles[item.cell_id][lead][P50]) for lead in range(HORIZON)],
                "below_45_pct_by_day": [pct(p_by_cell[item.cell_id][lead]) for lead in range(HORIZON)],
            }
            for item in chosen
        ],
        "days": [day.isoformat() for day in days],
    }


def probe_reading_effect(
    cutoff: Cutoff,
    reading_pct: Annotated[float | None, Field(description="Probe reading in % volumetric moisture at 30 cm, as the grower typed it (e.g. 21.5). Leave empty to get only the reading that flips the decision.")] = None,
    sector: SectorName = None,
    farm_id: FarmId = DEFAULT_FARM,
) -> dict[str, Any]:
    """What a probe reading changes: the model's own estimate of the reading, the reading below which the decision becomes "start", and, for a given reading, the new decision. Same stand-in as the page: the sector's forecast is shifted by the gap between the reading and the model, and the call is made at 16 % with no band."""
    farm = read_farm_context(farm_id)
    runbook = load_runbook()
    cells = [item.cell_id for item in farm.sectors]
    quantiles = read_forecast(cells, cutoff)
    observed = read_observed(cells, cutoff, cutoff)
    base = decide_farm(farm, chances(quantiles, runbook.trigger_swi), runbook, runbook.band)
    target = farm.sector(sector) if sector else farm.sector_of(base.hinge_plot_id)
    now = observed.get((target.cell_id, cutoff))
    if now is None:
        raise ValueError(f"SIM2 has no value on {cutoff} for cell {target.cell_id}")

    def outcome(reading: float) -> FarmDecision:
        shift = volumetric_to_swi(reading, target.wilting_point, target.field_capacity) - now
        return decide_farm(farm, chances(quantiles, runbook.trigger_swi, {target.cell_id: shift}), runbook, band=0.0)

    low = max(MIN_READING, round(target.wilting_point, 3))
    high = min(MAX_READING, round(target.field_capacity, 3))
    flip = wettest_start(lambda reading: outcome(reading).action == "start", low, high)

    result: dict[str, Any] = {
        "cutoff": cutoff.isoformat(),
        "sector": target.name,
        "decision_without_reading": {"action": base.action, "action_label": ACTION_LABELS[base.action], "risk_pct": pct(base.probability)},
        "reading_needed": base.action == "ask" and target.cell_id == farm.sector_of(base.hinge_plot_id).cell_id,
        "model_estimate_reading_pct": pct(reading_from_swi(now, target.wilting_point, target.field_capacity)),
        "start_if_reading_at_or_below_pct": pct(flip),
        "reading_range_pct": [pct(low), pct(high)],
        "note": "Stand-in for the Timestral re-forecast the agents run once the reading is recorded (answer_ask).",
    }
    if reading_pct is not None:
        reading = reading_pct / 100
        if not MIN_READING <= reading <= MAX_READING:
            raise ValueError(f"a probe reading is between {MIN_READING * 100:g} and {MAX_READING * 100:g} % volumetric moisture; got {reading_pct}")
        after = outcome(reading)
        result["with_reading"] = {
            "reading_pct": round(reading_pct, 1),
            "water_pct": pct(volumetric_to_swi(reading, target.wilting_point, target.field_capacity)),
            "action": after.action,
            "action_label": ACTION_LABELS[after.action],
            "risk_pct": pct(after.probability),
            "most_exposed_plot": short_plot(after.hinge_plot_id),
            "start_date": (cutoff + timedelta(days=1)).isoformat() if after.action == "start" else None,
            "review_date": (cutoff + timedelta(days=runbook.review_days)).isoformat() if after.action == "wait" else None,
        }
    return result


def national_risk(
    cutoff: Cutoff,
    lead_days: Annotated[int, Field(ge=1, le=14, description="How many days after cutoff.")] = 7,
) -> dict[str, Any]:
    """France-wide: how many of the 9,892 SIM2 cells are likely below the maize irrigation threshold `lead_days` after cutoff, and the regions most affected (Timestral 5M sweep)."""
    from farmanach.api import national  # the API module mounts this one: import at call time

    try:
        data = national(cutoff=cutoff, lead=lead_days, model_size="5M")
    except Exception as error:  # HTTPException when the sweep has no row for that date
        raise ValueError(getattr(error, "detail", str(error))) from error
    total = len(data["cells"])
    return {
        "cutoff": data["cutoff"],
        "lead_days": data["lead_day"],
        "cells": total,
        "cells_at_risk": data["at_risk"],
        "share_at_risk_pct": round(100 * data["at_risk"] / total, 1) if total else None,
        "at_risk_means": f"chance of being below 45 % above the {pct(data['cost_loss_ratio'])} % break-even",
        "regions": [{**region, "share_pct": round(100 * region["at_risk"] / region["cells"], 1)} for region in data["regions"][:12]],
    }


def backtest(season: Annotated[int, Field(description="Season year, 2024 or 2025.")] = 2025) -> dict[str, Any]:
    """How good the Timestral forecast was over a season, against persistence: error, interval coverage, onset detection and economic value by lead day."""
    from farmanach.api import backtest as rows

    data = rows(season=season, model_size="5M")
    if not data:
        raise ValueError(f"no backtest scores for season {season}")
    return {"season": season, "model_size": "5M", "rows": [{key: (round(value, 4) if isinstance(value, float) else value) for key, value in row.items()} for row in data]}


def open_asks(farm_id: FarmId = DEFAULT_FARM, limit: Annotated[int, Field(ge=1, le=50)] = 10) -> dict[str, Any]:
    """The probe readings the agents asked the grower for, newest first, with their status."""
    where = f"plot_id IN (SELECT plot_id FROM {database()}.plots FINAL WHERE farm_id = %(farm)s)"
    rows = sorted(latest_rows("asks", "ask_id", where, {"farm": farm_id}), key=lambda row: row["asked_at"], reverse=True)[:limit]
    return {
        "asks": [
            {
                "ask_id": row["ask_id"],
                "plot": short_plot(row["plot_id"]),
                "status": row["status"],
                "reason": row["reason"],
                "asked_at": row["asked_at"].isoformat(timespec="minutes"),
                "reading_pct": pct(row.get("value")) if row.get("value") is not None and row["status"] == "answered" else None,
            }
            for row in rows
        ]
    }


def work_orders(
    farm_id: FarmId = DEFAULT_FARM,
    status: Annotated[Literal["pending", "approved", "rejected", "any"], Field(description="Filter on status.")] = "any",
    limit: Annotated[int, Field(ge=1, le=50)] = 10,
) -> dict[str, Any]:
    """Work orders for the reel drafted by the agents, newest first: what they ask, why, and whether the grower approved them."""
    rows = sorted(latest_rows("outbox", "item_id", "farm_id = %(farm)s", {"farm": farm_id}), key=lambda row: row["created_at"], reverse=True)
    if status != "any":
        rows = [row for row in rows if row["status"] == status]
    orders = []
    for row in rows[:limit]:
        payload = json.loads(row["payload"] or "{}")
        orders.append(
            {
                "item_id": row["item_id"],
                "status": row["status"],
                "title": payload.get("title"),
                "action": payload.get("action"),
                "start_date": payload.get("start_date"),
                "message": payload.get("message"),
                "reason": payload.get("reason"),
                "created_at": row["created_at"].isoformat(timespec="minutes"),
                "decided_by": row["decided_by"] or None,
            }
        )
    return {"work_orders": orders}


def decide_work_order(
    item_id: Annotated[str, Field(description="The work order's item_id, from work_orders.")],
    status: Annotated[Literal["approved", "rejected"], Field(description="approved sends it to the reel; rejected cancels it.")],
    confirmed_by_grower: Annotated[bool, Field(description="True only if the grower explicitly said yes in this chat to this exact change.")] = False,
) -> dict[str, Any]:
    """Approve or reject a pending work order. This writes to the farm's records: first tell the grower what will happen and ask; call with confirmed_by_grower=true only after a clear yes."""
    if not confirmed_by_grower:
        return {"done": False, "error": "Not confirmed. Describe the work order and the change to the grower, ask for an explicit yes, then call again with confirmed_by_grower=true."}
    rows = latest_rows("outbox", "item_id", "item_id = %(item)s", {"item": item_id})
    if not rows:
        raise ValueError(f"unknown work order {item_id!r}")
    now = datetime.now(timezone.utc)
    row = decided_outbox_row(rows[0], status, "the grower, through the Farmanach chat agent", now)
    insert_rows("outbox", [row])
    return {"done": True, "item_id": item_id, "status": row["status"], "decided_at": row["decided_at"].isoformat(timespec="seconds")}


READ_TOOLS = (farm_overview, decision, sector_forecast, probe_reading_effect, national_risk, backtest, open_asks, work_orders)
for function in READ_TOOLS:
    server.tool(annotations=READ)(function)
server.tool(annotations=WRITE)(decide_work_order)

# Reachable from this machine and from LibreChat's container (host.docker.internal). Host checks stay on.
SECURITY = TransportSecuritySettings(
    allowed_hosts=["127.0.0.1:*", "localhost:*", "[::1]:*", "host.docker.internal:*"],
    allowed_origins=["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*", "http://host.docker.internal:*"],
)


def http_app():
    """The streamable HTTP app, stateless and JSON-only, to mount under /mcp."""
    return server.streamable_http_app(streamable_http_path="/", stateless_http=True, json_response=True, transport_security=SECURITY)
