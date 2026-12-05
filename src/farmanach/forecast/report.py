from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from farmanach.config import settings
from farmanach.core.runbook import load_runbook
from farmanach.db import query_rows
from farmanach.forecast.backtest import score_parameters

REGION_SQL = Path(__file__).resolve().parents[3] / "sql" / "041_backtest_by_region.sql"
LEADS = (1, 3, 7, 14)


def number(value: float | None, digits: int = 3) -> str:
    return "" if value is None else f"{value:.{digits}f}"


def season_table(rows: Sequence[Mapping]) -> str:
    by_key = {(row["lead_day"], row["method"]): row for row in rows}
    lines = [
        "| Lead (days) | Error, Timestral | Error, persistence | Coverage q10 to q90 | Onset cases | Onsets | Brier skill | Value, Timestral | Value, persistence |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for lead in sorted({row["lead_day"] for row in rows}):
        model, baseline = by_key.get((lead, "timestral")), by_key.get((lead, "persistence"))
        if model is None or baseline is None:
            continue
        lines.append(
            f"| {lead} | {number(model['mae'])} | {number(baseline['mae'])} | {number(model['coverage'], 2)} | {model['onset_cases']:,} | "
            f"{model['onset_events']:,} | {number(model['brier_skill'], 2)} | {number(model['value'], 2)} | {number(baseline['value'], 2)} |"
        )
    return "\n".join(lines)


def region_table(rows: Sequence[Mapping]) -> str:
    lines = ["| Region | Forecasts | Error, Timestral | Error, persistence | Coverage |", "|---|---:|---:|---:|---:|"]
    for row in rows:
        lines.append(f"| {row['region']} | {row['n']:,} | {number(row['mae'])} | {number(row['persistence_mae'])} | {number(row['coverage'], 2)} |")
    return "\n".join(lines)


def season_rows(season: int, model_size: str, inputs: str = "history") -> list[dict]:
    return query_rows(
        f"SELECT lead_day, method, n, mae, coverage, onset_cases, onset_events, brier_skill, value FROM {settings().clickhouse_database}.backtest_scores FINAL "
        "WHERE season = %(season)s AND model_size = %(size)s AND inputs = %(inputs)s AND lead_day IN %(leads)s ORDER BY lead_day, method",
        {"season": season, "size": model_size, "inputs": inputs, "leads": list(LEADS)},
    )


def region_rows(season: int, model_size: str, lead: int = 7, inputs: str = "history", first=None, last=None) -> list[dict]:
    parameters = {**score_parameters(season, model_size, inputs, load_runbook().cost_loss_ratio, first, last), "lead": lead}
    return query_rows(REGION_SQL.read_text(encoding="utf-8"), parameters)
