import asyncio
from datetime import date

import pytest

from farmanach import mcp_server as m
from farmanach.core.quantiles import QUANTILE_LEVELS

CUTOFF = date(2025, 6, 18)
CELLS = [
    {"cell_id": 372018810, "lambx": 3720, "lamby": 18810},
    {"cell_id": 380018810, "lambx": 3800, "lamby": 18810},
    {"cell_id": 364018810, "lambx": 3640, "lamby": 18810},
    {"cell_id": 372018730, "lambx": 3720, "lamby": 18730},
]


def test_sector_names_follow_the_page():
    # Same cells as the demo farm: the page shows nord, nord-est, nord-ouest and sud.
    assert m.sector_names(CELLS) == {
        372018810: "Secteur nord",
        380018810: "Secteur nord-est",
        364018810: "Secteur nord-ouest",
        372018730: "Secteur sud",
    }
    assert m.sector_names(CELLS[:1]) == {372018810: "Secteur unique"}


def farm() -> m.Farm:
    plots = [
        {"plot_id": "2023-1", "cell_id": 10, "area_ha": 12.0},
        {"plot_id": "2023-2", "cell_id": 20, "area_ha": 12.0},
    ]
    sectors = [
        m.Sector(10, "Secteur nord-est", 0.12, 0.30, (plots[0],)),
        m.Sector(20, "Secteur sud", 0.12, 0.30, (plots[1],)),
    ]
    return m.Farm("demo", "Demo", 12.0, plots, sectors)


@pytest.mark.parametrize("wanted", ["nord-est", "Nord Est", "secteur nord-est", "Secteur Nord-Est", "10", 10])
def test_sector_is_found_by_name_or_cell(wanted):
    assert farm().sector(wanted).cell_id == 10


def test_unknown_sector_lists_the_real_ones():
    with pytest.raises(ValueError, match="Secteur nord-est, Secteur sud"):
        farm().sector("ouest")


def test_wettest_start_matches_a_linear_scan():
    for limit in (0.137, 0.2214, 0.281):
        starts = lambda reading, limit=limit: reading <= limit + 1e-9  # noqa: E731
        expected = max(step / 1000 for step in range(136, 282) if starts(step / 1000))
        assert m.wettest_start(starts, 0.136, 0.281) == expected
    assert m.wettest_start(lambda reading: False, 0.136, 0.281) is None
    assert m.wettest_start(lambda reading: True, 0.136, 0.281) == 0.281


def flat(level: float) -> list[list[float]]:
    """14 days of 21 quantiles spread ±0.1 around `level`."""
    return [[level + 0.2 * (q - 0.5) for q in QUANTILE_LEVELS] for _ in range(14)]


@pytest.fixture
def fake_db(monkeypatch):
    monkeypatch.setattr(m, "read_farm_context", lambda farm_id: farm())
    monkeypatch.setattr(m, "read_forecast", lambda cells, cutoff: {10: flat(0.70), 20: flat(0.48)})
    monkeypatch.setattr(m, "read_observed", lambda cells, first, last: {(10, CUTOFF): 0.72, (20, CUTOFF): 0.50})


def test_decision_lists_plots_in_reel_order_with_finish_dates(fake_db):
    result = m.decision(CUTOFF)
    assert result["action"] in {"start", "wait", "ask"}
    assert result["water_today_pct"] == {"Secteur nord-est": 72.0, "Secteur sud": 50.0}
    plots = result["plots_in_reel_order"]
    assert [plot["order"] for plot in plots] == [1, 2]
    assert plots[0]["finished_on_if_started_tomorrow"] == "2025-06-19"
    assert plots[1]["finished_on_if_started_tomorrow"] == "2025-06-20"
    assert result["most_exposed_sector"] == "Secteur sud"


def test_probe_effect_drier_reading_starts_wetter_waits(fake_db):
    result = m.probe_reading_effect(CUTOFF, sector="sud")
    flip = result["start_if_reading_at_or_below_pct"]
    assert flip is not None and result["reading_range_pct"][0] <= flip <= result["reading_range_pct"][1]
    assert m.probe_reading_effect(CUTOFF, reading_pct=flip, sector="sud")["with_reading"]["action"] == "start"
    assert m.probe_reading_effect(CUTOFF, reading_pct=flip + 0.1, sector="sud")["with_reading"]["action"] == "wait"


def test_probe_reading_out_of_range_is_refused_in_percent(fake_db):
    with pytest.raises(ValueError, match="between 2 and 60 %"):
        m.probe_reading_effect(CUTOFF, reading_pct=0.25)


def test_sector_forecast_hides_hindsight_unless_asked(fake_db):
    days = m.sector_forecast(CUTOFF, "sud")["days"]
    assert len(days) == 14 and "actual_water_pct" not in days[0]
    assert "actual_water_pct" in m.sector_forecast(CUTOFF, "sud", include_actual=True)["days"][0]


def test_work_order_is_not_written_without_the_growers_yes(monkeypatch):
    monkeypatch.setattr(m, "insert_rows", lambda *args: pytest.fail("must not write"))
    monkeypatch.setattr(m, "latest_rows", lambda *args: pytest.fail("must not read"))
    assert m.decide_work_order("order-1", "approved")["done"] is False


def test_tools_are_registered_and_only_one_writes():
    tools = asyncio.run(m.server.list_tools())
    names = {tool.name for tool in tools}
    assert names == {fn.__name__ for fn in m.READ_TOOLS} | {"decide_work_order"}
    writers = {tool.name for tool in tools if not tool.annotations.read_only_hint}
    assert writers == {"decide_work_order"}
    assert all(tool.description for tool in tools)
