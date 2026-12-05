import json
from pathlib import Path

import pytest

from farmanach.data.rpg import distance_km, nearest_cell, parse_parcels

FIXTURE = Path(__file__).parent.parent / "fixtures" / "rpg_mont_de_marsan.json"
CELLS = [
    {"cell_id": 1, "lat": 43.90, "lon": -0.50},
    {"cell_id": 2, "lat": 43.97, "lon": -0.50},
    {"cell_id": 3, "lat": 48.85, "lon": 2.35},
]


def parcels():
    return parse_parcels(json.loads(FIXTURE.read_text()), 2023)


def test_parse_parcels_area_and_id():
    by_id = {parcel.plot_id: parcel for parcel in parcels()}
    assert len(by_id) == 20
    assert by_id["2023-263868"].area_ha == 2.02
    assert by_id["2023-263868"].crop_code == "MIS"
    assert sum(parcel.area_ha for parcel in by_id.values()) == pytest.approx(141.38)


def test_centroids_fall_in_the_queried_area():
    for parcel in parcels():
        assert 43.85 < parcel.lat < 43.93
        assert -0.57 < parcel.lon < -0.43


def test_distance_paris_to_mont_de_marsan():
    assert distance_km(48.8566, 2.3522, 43.8906, -0.4997) == pytest.approx(593, abs=10)


def test_nearest_cell_picks_the_closest():
    assert nearest_cell(43.91, -0.49, CELLS) == 1
    assert nearest_cell(43.96, -0.49, CELLS) == 2


def test_nearest_cell_rejects_far_points():
    with pytest.raises(ValueError, match="no SIM2 cell within"):
        nearest_cell(45.0, -30.0, CELLS)


def test_nearest_cell_rejects_empty_grid():
    with pytest.raises(ValueError):
        nearest_cell(43.9, -0.5, [])
