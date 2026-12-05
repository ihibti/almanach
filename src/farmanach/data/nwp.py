"""Archived rain forecasts by lead time from the Open-Meteo Previous Runs API.

Each hourly column `precipitation_previous_dayN` is the forecast issued N days
before the valid hour (N = 0 is the plain `precipitation` column). Daily totals
use the SIM2 water window: 24 hours from 06 UTC on the labelled date.
"""

from __future__ import annotations

import csv
import io
import json
import re
import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Sequence

import httpx

URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
MODEL = "ecmwf_ifs025"
VARIABLE = "precipitation"
MAX_LEAD = 7
MIN_HOURS = 22
CELLS_FILE = Path(__file__).resolve().parents[3] / "seed" / "cells.jsonl"

_LEAD_RE = re.compile(rf"^{VARIABLE}(?:_previous_day(\d+))?$")


def parse_csv(text: str) -> dict[str, list]:
    """Open-Meteo CSV (3 preamble lines, units in header names) -> hourly dict."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("time,"))
    reader = csv.reader(io.StringIO("\n".join(lines[start:])))
    header = [re.sub(r"\s*\(.*\)$", "", name).strip() for name in next(reader)]
    hourly: dict[str, list] = {name: [] for name in header}
    for row in reader:
        if not row:
            continue
        for name, raw in zip(header, row):
            if name == "time":
                hourly[name].append(raw)
            else:
                hourly[name].append(float(raw) if raw not in ("", "nan", "NaN") else None)
    return hourly


def lead_of(column: str) -> int | None:
    match = _LEAD_RE.match(column)
    if not match:
        return None
    return int(match.group(1) or 0)


def daily_by_lead(hourly: dict) -> list[dict[str, Any]]:
    """Rows of valid_date, lead_day, value: sum over 06 UTC to 06 UTC next day.

    A day with fewer than 22 hours present gives None.
    """
    times = [datetime.fromisoformat(t) for t in hourly["time"]]
    rows = []
    for column, values in hourly.items():
        lead = lead_of(column)
        if lead is None:
            continue
        sums: dict[date, float] = defaultdict(float)
        counts: dict[date, int] = defaultdict(int)
        for when, value in zip(times, values):
            day = (when - timedelta(hours=6)).date()
            if value is not None:
                sums[day] += value
                counts[day] += 1
        days = sorted({(when - timedelta(hours=6)).date() for when in times})
        for day in days:
            value = round(sums[day], 3) if counts[day] >= MIN_HOURS else None
            rows.append({"valid_date": day, "lead_day": lead, "value": value})
    return rows


def _cells(cell_ids: Sequence[int]) -> list[dict]:
    wanted = set(cell_ids)
    cells = [json.loads(line) for line in CELLS_FILE.read_text().splitlines() if line.strip()]
    found = [cell for cell in cells if cell["cell_id"] in wanted]
    missing = wanted - {cell["cell_id"] for cell in found}
    if missing:
        from farmanach.db import query_rows

        found += query_rows(
            "SELECT cell_id, lat, lon FROM farmanach.cells WHERE cell_id IN {ids:Array(UInt32)}",
            {"ids": sorted(missing)},
        )
    return found


def fetch(lat: float, lon: float, start: date, end: date, retries: int = 2) -> str:
    columns = [VARIABLE] + [f"{VARIABLE}_previous_day{n}" for n in range(1, MAX_LEAD + 1)]
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "hourly": ",".join(columns),
        "models": MODEL,
        "timezone": "GMT",
        "format": "csv",
    }
    for attempt in range(retries + 1):
        try:
            response = httpx.get(URL, params=params, timeout=60)
        except httpx.TransportError:
            if attempt < retries:  # the venue network drops TLS handshakes now and then
                time.sleep(10)
                continue
            raise
        if response.status_code == 429 and attempt < retries:
            time.sleep(60)
            continue
        response.raise_for_status()
        return response.text
    raise RuntimeError("unreachable")


def load_precipitation(cell_ids: Sequence[int], start: date, end: date) -> int:
    """Fetch and insert rain forecasts for leads 0..7, valid dates start..end.

    One request per cell. The table is a ReplacingMergeTree keyed on
    (variable, cell_id, valid_date, lead_day), so reruns do not duplicate.
    """
    from farmanach.db import insert_rows

    total = 0
    for i, cell in enumerate(_cells(cell_ids)):
        if i:
            time.sleep(1)
        # The 06 UTC window of `end` runs into the next day.
        hourly = parse_csv(fetch(cell["lat"], cell["lon"], start, end + timedelta(days=1)))
        rows = [
            {"cell_id": int(cell["cell_id"]), "variable": VARIABLE, **row}
            for row in daily_by_lead(hourly)
            if start <= row["valid_date"] <= end
        ]
        insert_rows("nwp_previous_runs", rows)
        total += len(rows)
    return total


def demo_cells() -> list[int]:
    return [json.loads(line)["cell_id"] for line in CELLS_FILE.read_text().splitlines() if line.strip()]


def covariate_cells(n: int) -> list[int]:
    """The demo farm's cells first, then a fixed hash sample of cells inside the region outlines.

    The hash order is stable, so the sample is the same on every server and spread over France
    roughly in proportion to each region's number of cells.
    """
    from farmanach.db import query_rows

    first = demo_cells()
    rest = query_rows(
        "SELECT cell_id FROM farmanach.cells FINAL WHERE region != '' AND cell_id NOT IN {ids:Array(UInt32)} "
        "ORDER BY cityHash64(cell_id) LIMIT {n:UInt32}",
        {"ids": first, "n": max(n - len(first), 0)},
    )
    return (first + [int(row["cell_id"]) for row in rest])[:n]


def loaded_cells(cell_ids: Sequence[int], start: date, end: date) -> set[int]:
    """Cells that already hold every lead for every day of the range, so a rerun after a 429 skips them."""
    from farmanach.db import query_rows

    expected = ((end - start).days + 1) * (MAX_LEAD + 1)
    rows = query_rows(
        "SELECT cell_id FROM farmanach.nwp_previous_runs FINAL WHERE variable = {v:String} "
        "AND cell_id IN {ids:Array(UInt32)} AND valid_date BETWEEN {s:Date} AND {e:Date} "
        "GROUP BY cell_id HAVING count() >= {x:UInt32}",
        {"v": VARIABLE, "ids": list(cell_ids), "s": start, "e": end, "x": expected},
    )
    return {int(row["cell_id"]) for row in rows}


def main() -> None:
    """python -m farmanach.data.nwp [start] [end] [number of cells, default: the demo farm's cells]"""
    import sys

    start = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2025, 5, 1)
    end = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date(2025, 7, 31)
    cells = covariate_cells(int(sys.argv[3])) if len(sys.argv) > 3 else demo_cells()
    todo = [cell for cell in cells if cell not in loaded_cells(cells, start, end)]
    print(f"{len(cells)} cells, {len(cells) - len(todo)} already loaded, {len(todo)} to fetch", flush=True)
    print(load_precipitation(todo, start, end))


if __name__ == "__main__":
    main()
