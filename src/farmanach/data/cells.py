"""SIM2 grid cells: coordinates, French region and per-cell soil constants."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

from farmanach import db

GRID_URL = "https://meteofrance.s3.sbg.io.cloud.ovh.net/data/REF_CC/SIM/coordonnees_grille_safran_lambert-2-etendu.csv"
REGIONS_URL = "https://raw.githubusercontent.com/gregoiredavid/france-geojson/master/regions-version-simplifiee.geojson"
SOIL_SQL = Path(__file__).resolve().parents[3] / "sql" / "020_cells_soil.sql"


def cell_id(lambx: int, lamby: int) -> int:
    return lambx * 100000 + lamby


def _num(text: str) -> float:
    return float(text.strip().replace(",", "."))


def parse_grid(text: str) -> list[dict]:
    cells = []
    for line in text.splitlines():
        parts = line.strip().split(";")
        if len(parts) < 4 or not parts[0].strip().isdigit():
            continue
        lambx, lamby = int(parts[0]), int(parts[1])
        cells.append({"cell_id": cell_id(lambx, lamby), "lambx": lambx, "lamby": lamby, "lat": _num(parts[2]), "lon": _num(parts[3])})
    return cells


def assign_regions(cells: list[dict], geojson: dict) -> dict[int, str]:
    shapes = [shape(feature["geometry"]) for feature in geojson["features"]]
    names = [feature["properties"]["nom"] for feature in geojson["features"]]
    tree = STRtree(shapes)
    regions = {}
    for cell in cells:
        point = Point(cell["lon"], cell["lat"])
        hits = tree.query(point, predicate="intersects")
        regions[cell["cell_id"]] = names[int(hits[0])] if len(hits) else ""
    return regions


def soil_constants() -> dict[int, tuple[float, float]]:
    rows = db.query_rows(db.statements(SOIL_SQL.read_text(encoding="utf-8"))[0])
    return {row["cell_id"]: (row["wilting_point"], row["field_capacity"]) for row in rows}


def build_rows(cells: list[dict], regions: dict[int, str], soil: dict[int, tuple[float, float]]) -> list[dict[str, Any]]:
    rows = []
    for cell in cells:
        wilting, capacity = soil.get(cell["cell_id"], (0.0, 0.0))
        rows.append({**cell, "region": regions.get(cell["cell_id"], ""), "wilting_point": wilting, "field_capacity": capacity})
    return rows


def load() -> int:
    cells = parse_grid(httpx.get(GRID_URL, timeout=60.0).text)
    regions = assign_regions(cells, httpx.get(REGIONS_URL, timeout=60.0).json())
    rows = build_rows(cells, regions, soil_constants())
    db.insert_rows("cells", rows)
    db.client().command("OPTIMIZE TABLE farmanach.cells FINAL")
    return len(rows)


if __name__ == "__main__":
    print(load())
