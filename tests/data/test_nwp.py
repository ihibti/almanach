from datetime import date
from pathlib import Path

import pytest

from farmanach.data.nwp import daily_by_lead, lead_of, parse_csv

FIXTURE = Path(__file__).parent.parent / "fixtures" / "openmeteo_previous_runs_sample.csv"


def hourly():
    return parse_csv(FIXTURE.read_text())


def test_parse_csv_skips_preamble_and_strips_units():
    data = hourly()
    assert data["time"][0] == "2025-05-01T00:00"
    assert "precipitation_previous_day7" in data
    assert len(data["time"]) == 54
    assert data["precipitation_previous_day7"][1] == 0.5


def test_lead_columns_map_to_lead_day():
    assert lead_of("precipitation") == 0
    assert lead_of("precipitation_previous_day3") == 3
    assert lead_of("time") is None
    leads = {row["lead_day"] for row in daily_by_lead(hourly())}
    assert leads == set(range(8))


def test_daily_sum_uses_06_utc_window():
    data = hourly()
    rows = {(r["valid_date"], r["lead_day"]): r["value"] for r in daily_by_lead(data)}
    expected = sum(data["precipitation_previous_day7"][6:30])
    assert rows[(date(2025, 5, 1), 7)] == pytest.approx(expected, abs=1e-3)
    # Hours 00..05 on 1 May belong to 30 April, which is short.
    assert rows[(date(2025, 4, 30), 7)] is None


def test_short_day_is_none():
    data = {
        "time": [f"2025-06-01T{h:02d}:00" for h in range(6, 24)] + [f"2025-06-02T{h:02d}:00" for h in range(6)],
        "precipitation": [1.0] * 24,
    }
    assert daily_by_lead(data) == [{"valid_date": date(2025, 6, 1), "lead_day": 0, "value": 24.0}]
    data["precipitation"][:3] = [None, None, None]
    assert daily_by_lead(data)[0]["value"] is None
