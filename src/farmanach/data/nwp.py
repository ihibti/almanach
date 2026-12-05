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
        response = httpx.get(URL, params=params, timeout=60)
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


def main() -> None:
    import sys

    start = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2025, 5, 1)
    end = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date(2025, 7, 31)
    cells = [json.loads(line)["cell_id"] for line in CELLS_FILE.read_text().splitlines() if line.strip()]
    print(load_precipitation(cells, start, end))


if __name__ == "__main__":
    main()
