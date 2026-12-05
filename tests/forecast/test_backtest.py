from datetime import date

import pytest

from farmanach.db import statements
from farmanach.forecast.backtest import SQL_PATH, cutoff_dates, score_parameters, season_window


def test_season_window():
    assert season_window(2025) == (date(2025, 5, 1), date(2025, 6, 30))


def test_cutoffs_every_two_days():
    days = cutoff_dates(date(2025, 5, 1), date(2025, 6, 30), 2)
    assert len(days) == 31 and days[0] == date(2025, 5, 1) and days[-1] == date(2025, 6, 30)


def test_zero_step_is_rejected():
    with pytest.raises(ValueError):
        cutoff_dates(date(2025, 5, 1), date(2025, 5, 3), 0)


def test_targets_reach_fourteen_days_past_the_last_cutoff():
    assert score_parameters(2026, "5M", "history", 0.16)["last_target"] == date(2026, 7, 14)


def test_sql_file_has_one_statement_per_method_and_names_every_parameter():
    parts = statements(SQL_PATH.read_text())
    assert len(parts) == 2
    assert "'timestral'" in parts[0] and "'persistence'" in parts[1]
    for part in parts:
        for name in score_parameters(2025, "5M", "history", 0.16):
            assert f"%({name})s" in part


def test_scoring_file_splits_into_selects_with_named_columns():
    from farmanach.forecast.backtest import SQL_PATH, select_statements

    parts = select_statements(SQL_PATH.read_text(encoding="utf-8"))
    assert len(parts) == 2
    for columns, select in parts:
        assert columns[:5] == ["season", "lead_day", "model_size", "inputs", "method"] and len(columns) == 13
        assert select.lstrip().startswith("SELECT") and "INSERT" not in select


def test_free_window_overrides_the_season():
    from datetime import date

    from farmanach.forecast.backtest import score_parameters

    p = score_parameters(2023, "5M", "history", 0.16, date(2023, 7, 1), date(2023, 7, 31))
    assert (p["first"], p["last"], str(p["last_target"])) == (date(2023, 7, 1), date(2023, 7, 31), "2023-08-14")
    assert score_parameters(2024, "5M", "history", 0.16)["first"] == date(2024, 5, 1)
