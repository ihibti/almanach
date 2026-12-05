from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

_local = threading.local()
_runs: dict[str, dict] = {}
_lock = threading.Lock()
KEEP = 50


def current() -> dict | None:
    return getattr(_local, "run", None)


@contextmanager
def tracking(key: str | None) -> Iterator[None]:
    if not key:
        yield
        return
    with _lock:
        while len(_runs) >= KEEP:
            _runs.pop(next(iter(_runs)))
        run = _runs.setdefault(key, {"steps": [], "scores": {}, "finished": False})
    _local.run = run
    try:
        yield
    finally:
        run["finished"] = True
        _local.run = None


def begin(name: str, kind: str, model: str | None) -> dict | None:
    run = current()
    if run is None:
        return None
    entry = {"name": name, "kind": kind, "model": model, "status": "running", "output": None, "error": None, "seconds": None, "started": time.monotonic()}
    run["steps"].append(entry)
    return entry


def end(entry: dict | None, output: Any = None, error: str | None = None, set_output: bool = False) -> None:
    if entry is None:
        return
    if set_output:
        entry["output"], entry["error"] = output, error
        return
    entry["status"] = "done"
    entry["seconds"] = round(time.monotonic() - entry["started"], 1)


def score(name: str, value: float, comment: str = "") -> None:
    run = current()
    if run is not None:
        run["scores"][name] = {"value": value, "comment": comment}


def snapshot(key: str) -> dict:
    run = _runs.get(key) or {"steps": [], "scores": {}, "finished": False}
    steps = [{name: value for name, value in step.items() if name != "started"} for step in run["steps"]]
    return {"steps": steps, "scores": dict(run["scores"]), "finished": run["finished"]}
