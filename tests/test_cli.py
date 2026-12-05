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
