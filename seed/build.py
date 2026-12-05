from __future__ import annotations

import argparse
import csv
import json
import subprocess
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from farmanach.data.rpg import nearest_cell, parse_parcels
from farmanach.forecast.service import forecast_quantiles, forecast_rows, utc_now
from farmanach.forecast.windows import left_pad

FARM_ID = "demo-mont-de-marsan"
FARM_NAME = "Demo farm near Mont-de-Marsan (real maize parcels, synthetic equipment)"
REEL_HA_PER_DAY = 12.0
RPG_YEAR = 2023
TRIGGER_SWI = 0.45
CONTEXT_DAYS = 730
HORIZON = 14
MODEL_SIZES = ("5M", "28M")
VARIABLES = (
    "PRENEI PRELIQ T FF Q DLI SSI HU EVAP ETP PE SWI SSWI_10J DRAINC RUNC RESR_NEIGE RESR_NEIGE6 "
    "HTEURNEIGE HTEURNEIGE6 HTEURNEIGEX SNOW_FRAC ECOULEMENT WG_RACINE WGI_RACINE TINF_H TSUP_H"
).split()


def read_grid(path: Path, regions_path: Path) -> list[dict]:
    regions = {}
    with regions_path.open() as handle:
        for row in csv.DictReader(handle):
            regions[(int(row["lambx"]), int(row["lamby"]))] = row["region"]
    cells = []
    with path.open() as handle:
        reader = csv.reader(handle, delimiter=";")
        next(reader)
        for lambx, lamby, lat, lon in reader:
            x, y = int(lambx), int(lamby)
            cells.append({"cell_id": x * 100000 + y, "lambx": x, "lamby": y, "lat": float(lat.replace(",", ".")), "lon": float(lon.replace(",", ".")), "region": regions.get((x, y), "")})
    return cells


def extract_sim2(clickhouse: Path, files: list[Path], cell_ids: list[int]) -> list[dict]:
    select = ", ".join(f"{name} AS {name.lower()}" for name in VARIABLES)
    wanted = ", ".join(str(cell_id) for cell_id in cell_ids)
    by_key = {}
    for path in files:
        query = (
            f"SELECT toUInt32(LAMBX) * 100000 + toUInt32(LAMBY) AS cell_id, "
            f"toString(toDate(parseDateTime(toString(DATE), '%Y%m%d'))) AS date, {select} "
            f"FROM file('{path}', 'CSVWithNames') WHERE cell_id IN ({wanted}) "
            f"FORMAT JSONEachRow SETTINGS format_csv_delimiter = ';'"
        )
        output = subprocess.run([str(clickhouse), "local", "-q", query], capture_output=True, text=True, check=True).stdout
        for line in output.splitlines():
            row = json.loads(line)
            by_key[(row["cell_id"], row["date"])] = row
    return [by_key[key] for key in sorted(by_key)]


def soil_constants(wg: np.ndarray, swi: np.ndarray) -> tuple[float, float]:
    slope, intercept = np.polyfit(wg, swi, 1)
    return float(-intercept / slope), float((1 - intercept) / slope)


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w") as handle:
        for row in rows:
            handle.write(json.dumps(row, default=str, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--clickhouse", type=Path, required=True)
    parser.add_argument("--grid", type=Path, required=True)
    parser.add_argument("--regions", type=Path, required=True)
    parser.add_argument("--parcels", type=Path, required=True)
    parser.add_argument("--sim2", type=Path, nargs="+", required=True)
    parser.add_argument("--out", type=Path, default=Path("seed"))
    parser.add_argument("--first", type=date.fromisoformat, default=date(2025, 5, 1))
    parser.add_argument("--last", type=date.fromisoformat, default=date(2025, 6, 30))
    parser.add_argument("--step", type=int, default=2)
    args = parser.parse_args()

    grid = read_grid(args.grid, args.regions)
    parcels = parse_parcels(json.loads(args.parcels.read_text()), RPG_YEAR)
    plots = [
        {"plot_id": p.plot_id, "farm_id": FARM_ID, "cell_id": nearest_cell(p.lat, p.lon, grid), "area_ha": p.area_ha, "crop_code": p.crop_code, "rpg_year": p.rpg_year, "lat": round(p.lat, 6), "lon": round(p.lon, 6)}
        for p in parcels
    ]
    cell_ids = sorted({plot["cell_id"] for plot in plots})
    sim2 = extract_sim2(args.clickhouse, args.sim2, cell_ids)

    series = {cell_id: [(row["date"], row["swi"], row["wg_racine"]) for row in sim2 if row["cell_id"] == cell_id] for cell_id in cell_ids}
    cells = []
    for cell in grid:
        if cell["cell_id"] in series:
            recent = series[cell["cell_id"]][-365:]
            wilting, capacity = soil_constants(np.array([r[2] for r in recent]), np.array([r[1] for r in recent]))
            cells.append({**cell, "wilting_point": round(wilting, 4), "field_capacity": round(capacity, 4)})

    cutoffs = []
    day = args.first
    while day <= args.last:
        cutoffs.append(day)
        day += timedelta(days=args.step)

    contexts, index = [], []
    for cutoff in cutoffs:
        for cell_id in cell_ids:
            history = np.array([swi for stamp, swi, _ in series[cell_id] if stamp <= cutoff.isoformat()], dtype=np.float32)
            contexts.append(left_pad(history, CONTEXT_DAYS))
            index.append((cutoff, cell_id))
    stacked = np.stack(contexts)

    stamp = utc_now()
    forecasts = []
    for size in MODEL_SIZES:
        quantiles = forecast_quantiles(stacked, size, HORIZON)
        for position, cutoff in enumerate(cutoffs):
            block = slice(position * len(cell_ids), (position + 1) * len(cell_ids))
            forecasts += forecast_rows(f"seed-{size}-{cutoff.isoformat()}", cell_ids, cutoff, quantiles[block], size, "history", TRIGGER_SWI, made_at=stamp)

    args.out.mkdir(exist_ok=True)
    write_jsonl(args.out / "farms.jsonl", [{"farm_id": FARM_ID, "name": FARM_NAME, "reel_ha_per_day": REEL_HA_PER_DAY, "equipment_synthetic": 1}])
    write_jsonl(args.out / "plots.jsonl", plots)
    write_jsonl(args.out / "cells.jsonl", cells)
    write_jsonl(args.out / "sim2_daily.jsonl", sim2)
    write_jsonl(args.out / "forecasts.jsonl", forecasts)
    print(f"plots {len(plots)} | cells {cell_ids} | sim2 rows {len(sim2)} ({sim2[0]['date']} to {sim2[-1]['date']}) | cutoffs {len(cutoffs)} | forecast rows {len(forecasts)}")


if __name__ == "__main__":
    main()
