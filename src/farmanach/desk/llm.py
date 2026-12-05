from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

import httpx

from farmanach.config import settings

MISTRAL_URL = "https://api.mistral.ai/v1/chat/completions"
RETRY_STATUS = (429, 500, 502, 503, 504)
ORCHESTRATOR_EFFORT = "low"
# shortcut: standard global prices and the medium alias as of 2026-12-05; refresh when Mistral changes either.
PRICES = {"mistral-large-4-0": (0.7, 0.07, 2.1), "mistral-medium-latest": (1.5, 0.15, 7.5), "mistral-small-latest": (0.15, 0.015, 0.6)}


def estimate_cost(model: str, tokens_in: int, tokens_out: int, cached: int) -> float | None:
    rates = PRICES.get(model)
    if rates is None or not 0 <= cached <= tokens_in:
        return None
    return ((tokens_in - cached) * rates[0] + cached * rates[1] + tokens_out * rates[2]) / 1_000_000


@dataclass(frozen=True)
class Reply:
    text: str
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0
    cost_usd: float | None = None


class LLM(Protocol):
    def complete(self, model: str, messages: Sequence[Mapping]) -> Reply: ...


def reply_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, Sequence):
        return "".join(chunk.get("text", "") for chunk in content if isinstance(chunk, Mapping) and chunk.get("type") == "text")
    return ""


class MistralLLM:
    def __init__(self, api_key: str | None = None, timeout: float = 90.0, effort: Mapping[str, str] | None = None) -> None:
        s = settings()
        self.api_key = api_key or s.mistral_api_key
        self.timeout = timeout
        self.effort = dict(effort) if effort is not None else {s.orchestrator_model: ORCHESTRATOR_EFFORT}

    def complete(self, model: str, messages: Sequence[Mapping]) -> Reply:
        payload = {"model": model, "temperature": 0, "response_format": {"type": "json_object"}, "messages": list(messages)}
        if model in self.effort:
            payload["reasoning_effort"] = self.effort[model]
        started = time.monotonic()
        for attempt in (1, 2, 3):
            response = httpx.post(MISTRAL_URL, headers={"Authorization": f"Bearer {self.api_key}"}, json=payload, timeout=self.timeout)
            if response.status_code not in RETRY_STATUS or attempt == 3:
                break
            time.sleep(2.0 * attempt)
        response.raise_for_status()
        body = response.json()
        usage = body.get("usage", {})
        tokens_in = int(usage.get("prompt_tokens", 0))
        tokens_out = int(usage.get("completion_tokens", 0))
        cached = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0))
        return Reply(
            text=reply_text(body["choices"][0]["message"]["content"]),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=int((time.monotonic() - started) * 1000),
            cost_usd=estimate_cost(model, tokens_in, tokens_out, cached) if usage and usage.get("service_tier", "standard") == "standard" else None,
        )
