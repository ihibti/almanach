from datetime import date, datetime

import numpy as np
import pytest

from farmanach.forecast.service import forecast_rows

STAMP = datetime(2026, 12, 5, 13, 0, 0)


def quantiles(cells, leads):
    base = np.array([0.30 + 0.01 * i for i in range(21)])
    return np.stack([np.stack([base - 0.01 * lead for lead in range(leads)]) for _ in range(cells)])


def test_one_row_per_cell_and_lead():
    rows = forecast_rows("r1", [10, 20], date(2025, 5, 21), quantiles(2, 3), "5M", "history", 0.45, made_at=STAMP)
    assert len(rows) == 6
    assert [(row["cell_id"], row["lead_day"]) for row in rows] == [(10, 1), (10, 2), (10, 3), (20, 1), (20, 2), (20, 3)]


def test_target_date_is_cutoff_plus_lead():
    rows = forecast_rows("r1", [10], date(2025, 5, 30), quantiles(1, 3), "5M", "history", 0.45, made_at=STAMP)
    assert [row["target_date"] for row in rows] == [date(2025, 5, 31), date(2025, 6, 1), date(2025, 6, 2)]


def test_probability_and_metadata_are_stored():
    row = forecast_rows("r1", [10], date(2025, 5, 21), quantiles(1, 1), "28M", "history", 0.40, anchored_by="ask-1", made_at=STAMP)[0]
    assert row["p_below_trigger"] == pytest.approx(0.50)
    assert row["trigger_value"] == 0.40
    assert (row["model_size"], row["inputs"], row["anchored_by"], row["made_at"], row["variable"]) == ("28M", "history", "ask-1", STAMP, "swi")
    assert len(row["quantiles"]) == 21


def test_shape_mismatch_is_rejected():
    with pytest.raises(ValueError, match="shape"):
        forecast_rows("r1", [10, 20, 30], date(2025, 5, 21), quantiles(2, 3), "5M", "history", 0.45)
