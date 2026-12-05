import json
from datetime import date

import pytest

from farmanach.core.round import farm_decision
from farmanach.core.runbook import load_runbook
from farmanach.core.table_run import hindsight_from_realized, plot_forecasts, table_rows

PLOTS = [
    {"plot_id": "2023-1", "cell_id": 10, "area_ha": 12.0},
    {"plot_id": "2023-2", "cell_id": 20, "area_ha": 12.0},
]
RISING = [0.05 * k for k in range(1, 15)]
STEEP = [min(1.0, 0.1 * k) for k in range(1, 15)]
FLAT = [0.0] * 14
CUTOFF = date(2025, 6, 20)


def decision(p_by_cell):
    return farm_decision(plot_forecasts(PLOTS, p_by_cell), 12.0, 0.16)


def test_missing_forecast_is_named():
    with pytest.raises(ValueError, match=r"\[20\]"):
        plot_forecasts(PLOTS, {10: RISING})


def test_one_row_per_plot_with_watering_dates_when_starting():
    rows = table_rows("r1", "farm", CUTOFF, decision({10: STEEP, 20: STEEP}), 0.16, {"model_size": "5M"})
    assert [row["plot_id"] for row in rows] == ["2023-1", "2023-2"]
    assert {row["action"] for row in rows} == {"start"}
    assert [row["start_date"] for row in rows] == [date(2025, 6, 21), date(2025, 6, 21)]
    assert [row["watered_on"] for row in rows] == [date(2025, 6, 21), date(2025, 6, 22)]
    assert all(row["source"] == "table" and row["cost_loss_ratio"] == 0.16 for row in rows)
    assert json.loads(rows[0]["inputs"]) == {"model_size": "5M"}
    assert "2023-2" in rows[0]["hinge_factor"]


def test_no_start_date_when_waiting():
    rows = table_rows("r1", "farm", CUTOFF, decision({10: FLAT, 20: FLAT}), 0.16, {})
    assert {row["action"] for row in rows} == {"wait"}
    assert all(row["start_date"] is None and row["watered_on"] is None for row in rows)


def test_hindsight_start_when_a_plot_dries_before_the_delayed_round_reaches_it():
    runbook = load_runbook()
    dry_on_day_3 = [0.6] * 2 + [0.44] * 12
    assert hindsight_from_realized(PLOTS, {10: [0.6] * 14, 20: dry_on_day_3}, 12.0, runbook) == "start"


def test_hindsight_wait_when_the_delayed_round_still_arrives_first():
    runbook = load_runbook()
    dry_on_day_5 = [0.6] * 4 + [0.44] * 10
    assert hindsight_from_realized(PLOTS, {10: [0.6] * 14, 20: dry_on_day_5}, 12.0, runbook) == "wait"


def test_asking_rows_carry_the_ask_action():
    rows = table_rows("r1", "farm", CUTOFF, decision({10: RISING, 20: RISING}), 0.16, {})
    assert {row["action"] for row in rows} == {"ask"}
    assert all(row["start_date"] is None for row in rows)
