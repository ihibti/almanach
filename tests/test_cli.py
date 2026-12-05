from datetime import date

import pytest

from farmanach.cli import SCHEMA_FILES, build_parser, schema_paths


def test_sweep_parses_cutoff():
    args = build_parser().parse_args(["sweep", "--cutoff", "2025-06-20"])
    assert (args.command, args.cutoff, args.model_size, args.lead) == ("sweep", date(2025, 6, 20), "5M", 7)


def test_bad_date_exits_with_message(capsys):
    with pytest.raises(SystemExit) as exit_info:
        build_parser().parse_args(["sweep", "--cutoff", "20 June"])
    assert exit_info.value.code == 2
    assert "YYYY-MM-DD" in capsys.readouterr().err


def test_backtest_defaults():
    args = build_parser().parse_args(["backtest", "--season", "2026"])
    assert (args.season, args.model_size, args.step_days, args.score_only) == (2026, "5M", 2, False)


def test_schema_files_exist_in_the_repository():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    assert [path.name for path in schema_paths(root)] == [name.split("/")[-1] for name in SCHEMA_FILES]


def test_schema_paths_outside_the_repository_are_reported(tmp_path):
    with pytest.raises(FileNotFoundError, match="repository root"):
        schema_paths(tmp_path)


def test_seed_force_flag():
    assert build_parser().parse_args(["seed", "--force"]).force is True


def test_a_command_is_required():
    with pytest.raises(SystemExit):
        build_parser().parse_args([])


def test_backtest_free_window():
    from datetime import date

    args = build_parser().parse_args(["backtest", "--first", "2023-07-01", "--last", "2023-07-31", "--resume"])
    assert (args.season, args.first, args.last, args.resume) == (None, date(2023, 7, 1), date(2023, 7, 31), True)


def test_window_report_has_both_tables():
    from datetime import date

    from farmanach.cli import window_report

    rows = [
        {"lead_day": 7, "method": "timestral", "mae": 0.05, "coverage": 0.8, "onset_cases": 10, "onset_events": 2, "brier_skill": 0.3, "value": 0.5},
        {"lead_day": 7, "method": "persistence", "mae": 0.06, "coverage": None, "onset_cases": 10, "onset_events": 2, "brier_skill": -0.1, "value": 0.0},
    ]
    regions = [{"region": "Corse", "n": 5, "mae": 0.04, "persistence_mae": 0.05, "coverage": 0.9}]
    text = window_report(date(2023, 7, 1), date(2023, 7, 31), "5M", rows, regions, 120.0)
    assert "# Holdout 2023-07-01 to 2023-07-31" in text and "| 7 | 0.050 | 0.060 |" in text and "| Corse | 5 |" in text and "2.0 min" in text
