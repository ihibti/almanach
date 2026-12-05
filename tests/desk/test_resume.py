from datetime import date, datetime, timezone
from dataclasses import replace
from threading import Event, Thread

import pytest

from farmanach.desk import run
from farmanach.desk.trace import NullTracer


def test_failed_resume_leaves_original_ask_open(monkeypatch):
    ask = {"ask_id": "a1", "run_id": "r1", "plot_id": "p1", "status": "open", "kind": "probe_reading", "asked_at": datetime(2025, 6, 18, tzinfo=timezone.utc), "updated_at": datetime(2025, 6, 18, tzinfo=timezone.utc)}
    monkeypatch.setattr(run, "latest_rows", lambda *a, **k: [ask])
    monkeypatch.setattr(run, "query_rows", lambda sql, params: [] if "JSONExtractString(inputs, 'anchored_by')" in sql else [{"farm_id": "farm", "cutoff": date(2025, 6, 18), "source": "agents", "inputs": "{}"}] if ".decisions" in sql else [{"wilting_point": .18, "field_capacity": .33}])
    monkeypatch.setattr(run, "read_farm", lambda *a: (10., [{"plot_id": "p1", "cell_id": 1}]))
    monkeypatch.setattr(run, "forecast_cutoff", lambda *a, **k: "f1")
    monkeypatch.setattr(run, "run_farm", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("resume failed")))
    monkeypatch.setattr(run, "insert_rows", lambda *a: pytest.fail("must leave ask open"))
    with pytest.raises(RuntimeError, match="resume failed"):
        run.answer_ask("a1", .25, llm=object(), tracer=NullTracer())


def test_retry_reuses_completed_resumed_run(monkeypatch):
    ask = {"ask_id": "a1", "run_id": "r1", "plot_id": "p1", "status": "open", "kind": "probe_reading", "asked_at": datetime(2025, 6, 18, tzinfo=timezone.utc), "updated_at": datetime(2025, 6, 18, tzinfo=timezone.utc)}
    monkeypatch.setattr(run, "latest_rows", lambda *a, **k: [ask])
    def query(sql, params):
        if "JSONExtractString(inputs, 'anchored_by')" in sql:
            return [{"run_id": "r2", "trace_id": "t2", "action": "start", "start_date": date(2025, 6, 19), "reading": .25}]
        if ".outbox" in sql:
            return [{"item_id": "o1"}]
        return [{"farm_id": "farm", "cutoff": date(2025, 6, 18), "source": "agents", "inputs": "{}"}]
    monkeypatch.setattr(run, "query_rows", query)
    monkeypatch.setattr(run, "forecast_cutoff", lambda *a, **k: pytest.fail("must reuse prior run"))
    monkeypatch.setattr(run, "run_farm", lambda *a, **k: pytest.fail("must reuse prior run"))
    writes = []
    monkeypatch.setattr(run, "insert_rows", lambda table, rows: writes.extend(rows))
    result = run.answer_ask("a1", .25, tracer=NullTracer())
    assert result.run_id == "r2" and result.outbox_id == "o1"
    assert writes[0]["status"] == "answered"


def test_review_ask_cannot_be_answered_as_probe_reading(monkeypatch):
    monkeypatch.setattr(run, "latest_rows", lambda *a, **k: [{"ask_id": "a1", "status": "open", "kind": "review"}])
    monkeypatch.setattr(run, "query_rows", lambda *a, **k: pytest.fail("must reject before reading or writing"))
    with pytest.raises(ValueError, match="probe"):
        run.answer_ask("a1", .25, tracer=NullTracer())


def test_non_finite_reading_is_rejected_before_database_access(monkeypatch):
    monkeypatch.setattr(run, "latest_rows", lambda *a, **k: pytest.fail("must reject invalid reading first"))
    with pytest.raises(ValueError, match="finite"):
        run.answer_ask("a1", float("nan"), tracer=NullTracer())


def test_invalid_percentage_leaves_ask_open(monkeypatch):
    ask = {"ask_id": "a1", "run_id": "r1", "plot_id": "p1", "status": "open", "kind": "probe_reading"}
    monkeypatch.setattr(run, "latest_rows", lambda *a, **k: [ask])
    def query(sql, params):
        if "JSONExtractString(inputs, 'anchored_by')" in sql:
            return []
        if ".decisions" in sql:
            return [{"farm_id": "farm", "cutoff": date(2025, 6, 18), "source": "agents", "inputs": "{}"}]
        return [{"wilting_point": .18, "field_capacity": .33}]
    monkeypatch.setattr(run, "query_rows", query)
    monkeypatch.setattr(run, "read_farm", lambda *a: (10., [{"plot_id": "p1", "cell_id": 1}]))
    monkeypatch.setattr(run, "forecast_cutoff", lambda *a, **k: pytest.fail("must not forecast"))
    monkeypatch.setattr(run, "insert_rows", lambda *a: pytest.fail("must leave ask open"))
    with pytest.raises(ValueError, match="fraction"):
        run.answer_ask("a1", 25., llm=object(), tracer=NullTracer())


def test_real_run_requires_tracing_credentials_before_reading_data(monkeypatch):
    settings = run.settings()
    monkeypatch.setattr(run, "settings", lambda: replace(settings, langfuse_public_key="", langfuse_secret_key=""))
    monkeypatch.setattr(run, "gather", lambda *a, **k: pytest.fail("must not run without tracing"))
    with pytest.raises(RuntimeError, match="Langfuse"):
        run.run_farm("farm", date(2025, 6, 18), llm=object())


def test_concurrent_answers_are_serialized_within_one_process(monkeypatch):
    entered, release, second_entered = Event(), Event(), Event()
    def answer(ask_id, value, llm, tracer, language):
        if ask_id == "first":
            entered.set()
            assert release.wait(2)
        else:
            second_entered.set()
    monkeypatch.setattr(run, "_answer_ask", answer)
    first = Thread(target=run.answer_ask, args=("first", .25))
    second = Thread(target=run.answer_ask, args=("second", .25))
    first.start()
    assert entered.wait(2)
    second.start()
    assert not second_entered.wait(.05)
    release.set()
    first.join(2)
    second.join(2)
    assert second_entered.is_set()
