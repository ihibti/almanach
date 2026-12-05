from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    clickhouse_host: str
    clickhouse_port: int
    clickhouse_user: str
    clickhouse_password: str
    clickhouse_database: str
    mistral_api_key: str
    orchestrator_model: str
    subagent_model: str
    langfuse_public_key: str
    langfuse_secret_key: str
    langfuse_host: str
    models_dir: str


def _port(raw: str) -> int:
    try:
        return int(raw)
    except ValueError as error:
        raise ValueError(f"CLICKHOUSE_PORT must be an integer, got {raw!r}") from error


def settings(env: Mapping[str, str] | None = None) -> Settings:
    if env is None:
        load_dotenv(Path.cwd() / ".env")
        env = os.environ
    return Settings(
        clickhouse_host=env.get("CLICKHOUSE_HOST", "localhost"),
        clickhouse_port=_port(env.get("CLICKHOUSE_PORT", "8443")),
        clickhouse_user=env.get("CLICKHOUSE_USER", "default"),
        clickhouse_password=env.get("CLICKHOUSE_PASSWORD", ""),
        clickhouse_database=env.get("CLICKHOUSE_DATABASE", "farmanach"),
        mistral_api_key=env.get("MISTRAL_API_KEY", ""),
        orchestrator_model=env.get("MISTRAL_ORCHESTRATOR_MODEL") or "mistral-large-4-0",
        subagent_model=env.get("MISTRAL_SUBAGENT_MODEL") or "mistral-medium-latest",
        langfuse_public_key=env.get("LANGFUSE_PUBLIC_KEY", ""),
        langfuse_secret_key=env.get("LANGFUSE_SECRET_KEY", ""),
        langfuse_host=env.get("LANGFUSE_HOST") or env.get("LANGFUSE_BASE_URL") or "https://cloud.langfuse.com",
        models_dir=env.get("TIMESTRAL_MODELS_DIR", "models"),
    )
