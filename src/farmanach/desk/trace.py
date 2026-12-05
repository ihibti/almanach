from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from typing import Any, Protocol

from farmanach.config import settings
from farmanach.desk import progress


class Handle(Protocol):
    def done(self, output: Any = None, tokens_in: int | None = None, tokens_out: int | None = None, error: str | None = None, cost_usd: float | None = None) -> None: ...


class Tracer(Protocol):
    def step(self, name: str, kind: str = "span", input: Any = None, model: str | None = None): ...
    def trace_id(self) -> str: ...
    def score(self, name: str, value: float, comment: str = "") -> None: ...
    def url(self) -> str: ...
    def flush(self) -> None: ...


class NullHandle:
    def done(self, output: Any = None, tokens_in: int | None = None, tokens_out: int | None = None, error: str | None = None, cost_usd: float | None = None) -> None:
        return None


class NullTracer:
    def __init__(self) -> None:
        self.steps: list[tuple[str, str]] = []
        self.scores: dict[str, float] = {}

    @contextmanager
    def step(self, name: str, kind: str = "span", input: Any = None, model: str | None = None) -> Iterator[NullHandle]:
        self.steps.append((kind, name))
        yield NullHandle()

    def trace_id(self) -> str:
        return ""

    def score(self, name: str, value: float, comment: str = "") -> None:
        self.scores[name] = value

    def url(self) -> str:
        return ""

    def flush(self) -> None:
        return None


class LangfuseHandle:
    def __init__(self, observation: Any, entry: dict | None = None) -> None:
        self.observation = observation
        self.entry = entry

    def done(self, output: Any = None, tokens_in: int | None = None, tokens_out: int | None = None, error: str | None = None, cost_usd: float | None = None) -> None:
        progress.end(self.entry, output, error, set_output=True)
        fields: dict[str, Any] = {"output": output}
        if cost_usd is not None:
            fields["cost_details"] = {"total": float(cost_usd)}
        if tokens_in is not None or tokens_out is not None:
            fields["usage_details"] = {"input": int(tokens_in or 0), "output": int(tokens_out or 0)}
        if error:
            fields["level"] = "ERROR"
            fields["status_message"] = error
        if cost_usd is not None:
            fields["cost_details"] = {"total": cost_usd}
        self.observation.update(**fields)


@lru_cache(maxsize=1)
def langfuse_client() -> Any:
    from langfuse import Langfuse

    s = settings()
    return Langfuse(public_key=s.langfuse_public_key, secret_key=s.langfuse_secret_key, host=s.langfuse_host)


class LangfuseTracer:
    def __init__(self, session_id: str = "", tags: tuple[str, ...] = ()) -> None:
        self.client = langfuse_client()
        self.session_id = session_id
        self.tags = list(tags)
        self.current = ""

    @contextmanager
    def step(self, name: str, kind: str = "span", input: Any = None, model: str | None = None) -> Iterator[LangfuseHandle]:
        from langfuse import propagate_attributes

        extra = {"model": model} if model else {}
        entry = progress.begin(name, kind, model)
        try:
            with self.client.start_as_current_observation(name=name, as_type=kind, input=input, **extra) as observation:
                if not self.current:
                    self.current = self.client.get_current_trace_id() or ""
                    with propagate_attributes(session_id=self.session_id or None, tags=self.tags or None, trace_name=name):
                        yield LangfuseHandle(observation, entry)
                else:
                    yield LangfuseHandle(observation, entry)
        finally:
            progress.end(entry)

    def trace_id(self) -> str:
        return self.current

    def score(self, name: str, value: float, comment: str = "") -> None:
        progress.score(name, value, comment)
        if self.current:
            self.client.create_score(name=name, value=float(value), trace_id=self.current, comment=comment or None)

    def url(self) -> str:
        return (self.client.get_trace_url(trace_id=self.current) or "") if self.current else ""

    def flush(self) -> None:
        self.client.flush()
