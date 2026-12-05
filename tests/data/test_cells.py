from pathlib import Path

from farmanach.data.cells import SOIL_SQL, assign_regions, build_rows, parse_grid

FIXTURE = Path(__file__).parent.parent / "fixtures" / "grid_sample.csv"
SQUARE = {
    "features": [
        {"properties": {"nom": "Bretagne"}, "geometry": {"type": "Polygon", "coordinates": [[[-5.5, 47.0], [-1.0, 47.0], [-1.0, 49.0], [-5.5, 49.0], [-5.5, 47.0]]]}},
    ]
}


def test_parse_grid_decimal_commas():
    [cell] = parse_grid("600;24010;48,3822;-4,96118")
    assert cell["cell_id"] == 60024010
    assert cell["lambx"] == 600 and cell["lamby"] == 24010
    assert cell["lat"] == 48.3822
    assert cell["lon"] == -4.96118


def test_parse_grid_skips_header():
    cells = parse_grid(FIXTURE.read_text())
    assert len(cells) == 3
    assert cells[-1]["cell_id"] == 1196016970


def test_assign_regions_inside_and_outside():
    cells = parse_grid(FIXTURE.read_text())
    regions = assign_regions(cells, SQUARE)
    assert regions[60024010] == "Bretagne"
    assert regions[1196016970] == ""


def test_build_rows_defaults_missing_soil_to_zero():
    cells = parse_grid("600;24010;48,3822;-4,96118")
    [row] = build_rows(cells, {60024010: "Bretagne"}, {})
    assert row["region"] == "Bretagne"
    assert row["wilting_point"] == 0.0 and row["field_capacity"] == 0.0


def test_soil_sql_fits_swi_against_wg_racine():
    sql = SOIL_SQL.read_text()
    assert "simpleLinearRegression(wg_racine, swi)" in sql
    assert "-kb.2 / kb.1" in sql and "(1 - kb.2) / kb.1" in sql
