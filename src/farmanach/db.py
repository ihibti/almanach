from __future__ import annotations

from datetime import datetime, timezone

from functools import lru_cache
from pathlib import Path
from typing import Any

import clickhouse_connect
from clickhouse_connect import common

from farmanach.config import settings

SECURE_PORTS = (443, 8443, 9440)


def latest_rows(table: str, key: str, where: str = "1", params: dict | None = None, order: str = "updated_at") -> list[dict]:
    return query_rows(f"SELECT * FROM {qualified(table, settings().clickhouse_database)} WHERE {where} ORDER BY {order} DESC LIMIT 1 BY {key}", params)


def as_utc(value: object) -> object:
    if isinstance(value, datetime) and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def qualified(table: str, database: str) -> str:
    return table if "." in table else f"{database}.{table}"


def statements(sql_text: str) -> list[str]:
    return [part.strip() for part in sql_text.split(";") if part.strip()]


@lru_cache(maxsize=1)
def client():
    s = settings()
    common.set_setting("autogenerate_session_id", False)
    return clickhouse_connect.get_client(
        host=s.clickhouse_host,
        port=s.clickhouse_port,
        username=s.clickhouse_user,
        password=s.clickhouse_password,
        secure=s.clickhouse_port in SECURE_PORTS,
    )


def query_rows(sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    return list(client().query(sql, parameters=params or {}).named_results())


def insert_rows(table: str, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    columns = list(rows[0].keys())
    data = [[row[column] for column in columns] for row in rows]
    client().insert(qualified(table, settings().clickhouse_database), data, column_names=columns)


def apply_sql_file(path: str | Path) -> int:
    parts = statements(Path(path).read_text(encoding="utf-8"))
    for part in parts:
        client().command(part)
    return len(parts)
