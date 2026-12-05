from datetime import date
from types import SimpleNamespace
import json

from farmanach.desk import dataset


def test_episodes_keep_each_trace_with_its_recorded_result(monkeypatch):
    queries = []
    monkeypatch.setattr(dataset, "query_rows", lambda sql, *a: queries.append(sql) or [{"cutoff": date(2025, 6, 18), "latest": ("r1", "t1", "ask", '{"table_action":"ask","rule_action":"start"}')}])
    monkeypatch.setattr(dataset, "hindsight_action", lambda farm, cutoff: "start")
    rows = dataset.episodes("demo")
    assert rows == [{"cutoff": "2025-06-18", "farm_id": "demo", "run_id": "r1", "trace_id": "t1", "action": "ask", "table_action": "ask", "rule_action": "start", "hindsight": "start"}]
    assert "JSONExtractString(inputs, 'anchored_by') = ''" in queries[0]


def test_dataset_items_link_existing_trace_and_expected_hindsight():
    class Client:
        def __init__(self):
            self.items = []
        def create_dataset(self, **kwargs):
            self.dataset = kwargs
        def create_dataset_item(self, **kwargs):
            self.items.append(kwargs)
    row = {"cutoff": "2025-06-18", "farm_id": "demo", "run_id": "r1", "trace_id": "t1", "action": "ask", "table_action": "ask", "rule_action": "start", "hindsight": "start", "future_backtest_evidence": True}
    client = Client()
    dataset.publish(client, [row])
    assert client.dataset["name"] == "onset-episodes-v1"
    assert client.items[0]["source_trace_id"] == "t1"
    assert client.items[0]["expected_output"] == {"hindsight": "start"}
    assert client.items[0]["metadata"]["action"] == "ask"
    assert client.items[0]["metadata"]["future_backtest_evidence"] is True
    assert "future" in client.dataset["description"].lower()


def test_evidence_audit_marks_replay_year_and_unknown_inputs():
    message = [{"role": "user", "content": json.dumps({"backtest": {"scores": [{"season": 2025}]}})}]
    observation = SimpleNamespace(trace_id="t1", input=message)
    client = SimpleNamespace(api=SimpleNamespace(observations=SimpleNamespace(get_many=lambda **kwargs: SimpleNamespace(data=[observation], meta=SimpleNamespace(cursor=None)))))
    rows = [{"trace_id": "t1", "cutoff": "2025-06-18"}, {"trace_id": "t2", "cutoff": "2025-06-20"}]
    dataset.audit_evidence(client, rows)
    assert rows[0]["future_backtest_evidence"] is True
    assert rows[1]["future_backtest_evidence"] is None


def test_experiment_scores_label_leaked_evidence():
    scores = dataset.score_result(output={"action": "ask", "table_action": "wait", "future_backtest_evidence": True}, expected_output={"hindsight": "start"})
    assert {score["name"]: score["value"] for score in scores}["future_backtest_evidence"] == 1.0
