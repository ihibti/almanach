from __future__ import annotations

import sys
from pathlib import Path

from farmanach.config import settings
from farmanach.db import client, qualified, query_rows

TABLE_ORDER = ("farms", "plots", "cells", "sim2_daily", "forecasts", "decisions", "backtest_scores")
SEED_PREFIX = "seed-"


def seed_files(directory: str | Path) -> list[tuple[str, Path]]:
    root = Path(directory)
    return [(table, root / f"{table}.jsonl") for table in TABLE_ORDER if (root / f"{table}.jsonl").is_file()]


def load(directory: str | Path = "seed", force: bool = False) -> dict[str, int]:
    database = settings().clickhouse_database
    already = query_rows(f"SELECT count() AS n FROM {database}.forecasts WHERE startsWith(run_id, '{SEED_PREFIX}')")[0]["n"]
    if already and not force:
        return {}
    counts = {}
    national = query_rows(f"SELECT count() AS n FROM {database}.sim2_daily")[0]["n"]
    for table, path in seed_files(directory):
        if table == "sim2_daily" and national:
            continue
        block = path.read_bytes()
        client().raw_insert(qualified(table, database), insert_block=block, fmt="JSONEachRow")
        counts[table] = block.count(b"\n")
    return counts


def main() -> None:
    counts = load(force="--force" in sys.argv[1:])
    if not counts:
        print("seed rows are already present; pass --force to load them again")
        return
    for table, count in counts.items():
        print(f"{table}: {count} rows")


if __name__ == "__main__":
    main()
