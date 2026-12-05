from __future__ import annotations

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


def score_parameters(season: int, model_size: str, inputs: str, ratio: float) -> dict:
    first, last = season_window(season)
    return {"season": season, "size": model_size, "inputs": inputs, "ratio": ratio, "first": first, "last": last, "last_target": last + timedelta(days=HORIZON)}


def score(season: int, model_size: str = "5M", inputs: str = "history") -> int:
    parameters = score_parameters(season, model_size, inputs, load_runbook().cost_loss_ratio)
    parts = statements(SQL_PATH.read_text(encoding="utf-8"))
    for part in parts:
        client().command(part, parameters=parameters)
    return len(parts)


def run_backtest(season: int, model_size: str = "5M", inputs: str = "history", step_days: int = 2) -> None:
    first, last = season_window(season)
    for cutoff in cutoff_dates(first, last, step_days):
        forecast_cutoff(cutoff, model_size=model_size, inputs=inputs, horizon=HORIZON)
    score(season, model_size, inputs)
