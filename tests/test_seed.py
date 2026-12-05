from farmanach.seed import seed_files


def test_seed_files_follow_table_order_and_skip_missing(tmp_path):
    for name in ("forecasts", "farms", "cells", "notes"):
        (tmp_path / f"{name}.jsonl").write_text("{}\n")
    assert [table for table, _ in seed_files(tmp_path)] == ["farms", "cells", "forecasts"]


def test_seed_files_empty_directory(tmp_path):
    assert seed_files(tmp_path) == []
