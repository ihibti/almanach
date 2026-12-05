"""Analog years: earlier years whose soil state near the same day of year looked like today's."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from farmanach.db import client

SQL_PATH = Path(__file__).resolve().parents[3] / "sql" / "030_analog_years.sql"
TRIGGER_SWI = 0.45
WINDOW_DAYS = 15


def statement() -> str:
    lines = [line for line in SQL_PATH.read_text(encoding="utf-8").splitlines() if not line.startswith("--")]
    return "\n".join(lines).strip().rstrip(";")


def fill(cutoff: date, k: int = 10, trigger: float = TRIGGER_SWI, window: int = WINDOW_DAYS) -> int:
    """Replaces the cutoff's rows with the k closest earlier years per cell. Returns rows for the cutoff."""
    params = {"cutoff": cutoff, "k": k, "trigger": trigger, "window": window}
    # The ReplacingMergeTree key keeps years that a rerun no longer picks, so clear the cutoff first.
    client().command("DELETE FROM farmanach.analog_years WHERE cutoff = {cutoff:Date}", parameters={"cutoff": cutoff})
    client().command(statement(), parameters=params, settings={"max_execution_time": 1800})
    return int(client().command(f"SELECT count() FROM farmanach.analog_years FINAL WHERE cutoff = '{cutoff.isoformat()}'"))


if __name__ == "__main__":
    import sys
    import time

    day = date.fromisoformat(sys.argv[1])
    start = time.time()
    rows = fill(day, k=int(sys.argv[2]) if len(sys.argv) > 2 else 10)
    print(f"{day}: {rows} rows in {time.time() - start:.1f} s")
