from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

from farmanach.core.runbook import load_runbook
from farmanach.db import client, statements
from farmanach.forecast.service import forecast_cutoff

SQL_PATH = Path(__file__).resolve().parents[3] / "sql" / "040_backtest.sql"
HORIZON = 14


def season_window(season: int) -> tuple[date, date]:
    return date(season, 5, 1), date(season, 6, 30)


def cutoff_dates(first: date, last: date, step_days: int) -> list[date]:
    if step_days < 1:
        raise ValueError(f"step_days must be at least 1, got {step_days}")
    days, day = [], first
    while day <= last:
        days.append(day)
        day += timedelta(days=step_days)
    return days


def score_parameters(season: int, model_size: str, inputs: str, ratio: float, first: date | None = None, last: date | None = None) -> dict:
    if first is None or last is None:
        first, last = season_window(season)
    return {"season": season, "size": model_size, "inputs": inputs, "ratio": ratio, "first": first, "last": last, "last_target": last + timedelta(days=HORIZON)}


def select_statements(sql_text: str) -> list[tuple[list[str], str]]:
    """Each INSERT ... SELECT of the scoring file as (column names, the SELECT alone), to score without writing."""
    selects = []
    for part in statements(sql_text):
        head, _, body = part.partition("\n")
        match = re.match(r"INSERT INTO \S+ \(([^)]*)\)", head.strip())
        if not match:
            raise ValueError(f"expected an INSERT INTO ... (columns) line, got {head[:60]!r}")
        selects.append(([name.strip() for name in match.group(1).split(",")], body))
    return selects


def score_window(first: date, last: date, model_size: str = "5M", inputs: str = "history") -> list[dict]:
    """Scores the forecasts of any window the same way as a season, without touching backtest_scores."""
    parameters = score_parameters(first.year, model_size, inputs, load_runbook().cost_loss_ratio, first, last)
    rows = []
    for columns, select in select_statements(SQL_PATH.read_text(encoding="utf-8")):
        result = client().query(select, parameters=parameters)
        rows += [dict(zip(columns, values)) for values in result.result_rows]
    return sorted(rows, key=lambda row: (row["lead_day"], row["method"]))


def forecast_cutoffs_done(first: date, last: date, model_size: str, inputs: str, min_cells: int = 9000) -> set[date]:
    """Cutoffs of the window that already hold a national forecast, so a rerun after a crash skips them."""
    result = client().query(
        "SELECT cutoff FROM farmanach.forecasts WHERE variable = 'swi' AND model_size = %(size)s AND inputs = %(inputs)s "
        "AND anchored_by = '' AND cutoff BETWEEN %(first)s AND %(last)s GROUP BY cutoff HAVING uniqExact(cell_id) >= %(cells)s",
        parameters={"size": model_size, "inputs": inputs, "first": first, "last": last, "cells": min_cells},
    )
    return {row[0] for row in result.result_rows}


def score(season: int, model_size: str = "5M", inputs: str = "history") -> int:
    parameters = score_parameters(season, model_size, inputs, load_runbook().cost_loss_ratio)
    parts = statements(SQL_PATH.read_text(encoding="utf-8"))
    for part in parts:
        client().command(part, parameters=parameters)
    return len(parts)


def forecast_window(first: date, last: date, model_size: str = "5M", inputs: str = "history", step_days: int = 2, resume: bool = False) -> list[date]:
    """Forecasts every cutoff of the window for all cells. Returns the cutoffs it forecast."""
    import time

    done = forecast_cutoffs_done(first, last, model_size, inputs) if resume else set()
    todo = [cutoff for cutoff in cutoff_dates(first, last, step_days) if cutoff not in done]
    print(f"{len(todo)} cutoffs to forecast ({len(done)} already stored)", flush=True)
    for index, cutoff in enumerate(todo, 1):
        started = time.monotonic()
        forecast_cutoff(cutoff, model_size=model_size, inputs=inputs, horizon=HORIZON)
        print(f"  {index}/{len(todo)} {cutoff} in {time.monotonic() - started:.0f} s", flush=True)
    return todo


def run_backtest(season: int, model_size: str = "5M", inputs: str = "history", step_days: int = 2, resume: bool = False) -> None:
    first, last = season_window(season)
    forecast_window(first, last, model_size, inputs, step_days, resume)
    score(season, model_size, inputs)
