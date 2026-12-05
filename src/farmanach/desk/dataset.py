"""Publish existing replay results to a Langfuse dataset without rerunning models."""

import argparse
import json
import uuid

from langfuse import Langfuse

from farmanach.config import settings
from farmanach.core.table_run import hindsight_action
from farmanach.db import query_rows

DATASET = "onset-episodes-v1"


def episodes(farm_id: str) -> list[dict]:
    db = settings().clickhouse_database
    rows = query_rows(f"""
        SELECT cutoff, argMax(tuple(run_id, trace_id, action, inputs), tuple(made_at, run_id)) AS latest
        FROM {db}.decisions
        WHERE farm_id = %(farm)s AND source = 'agents' AND trace_id != '' AND JSONExtractString(inputs, 'anchored_by') = ''
        GROUP BY cutoff ORDER BY cutoff
    """, {"farm": farm_id})
    episodes = []
    for row in rows:
        run_id, trace_id, action, inputs = row["latest"]
        note = json.loads(inputs)
        episodes.append({"cutoff": row["cutoff"].isoformat(), "farm_id": farm_id, "run_id": run_id,
                         "trace_id": trace_id, "action": action, "table_action": note["table_action"],
                         "rule_action": note["rule_action"], "hindsight": hindsight_action(farm_id, row["cutoff"])})
    return episodes


def publish(client: Langfuse, rows: list[dict]) -> None:
    client.create_dataset(name=DATASET, description="Demo farm replays linked to source traces. Historical runs may include future-season backtest evidence; check item metadata before interpreting scores.")
    for row in rows:
        item_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"farmanach:{row['farm_id']}:{row['cutoff']}"))
        client.create_dataset_item(dataset_name=DATASET, id=item_id,
            input={"farm_id": row["farm_id"], "cutoff": row["cutoff"]},
            expected_output={"hindsight": row["hindsight"]}, source_trace_id=row["trace_id"],
            metadata={**{key: row[key] for key in ("run_id", "trace_id", "action", "table_action", "rule_action")},
                      "future_backtest_evidence": row.get("future_backtest_evidence")})


def audit_evidence(client: Langfuse, rows: list[dict]) -> None:
    by_trace = {row["trace_id"]: row for row in rows}
    for row in rows:
        row["future_backtest_evidence"] = None
    cursor = None
    while True:
        page = client.api.observations.get_many(name="forecaster", fields="basic,io", limit=1000, cursor=cursor)
        for observation in page.data:
            row = by_trace.get(observation.trace_id)
            if row is None:
                continue
            try:
                messages = json.loads(observation.input) if isinstance(observation.input, str) else observation.input
                content = messages[-1]["content"]
                data = json.loads(content) if isinstance(content, str) else content
                scores = (data.get("backtest") or {}).get("scores", [])
                leak = any(int(score["season"]) >= int(row["cutoff"][:4]) for score in scores)
                row["future_backtest_evidence"] = bool(row["future_backtest_evidence"] or leak)
            except (TypeError, ValueError, KeyError, IndexError, AttributeError):
                continue
        cursor = page.meta.cursor
        if not cursor:
            return


def recorded_result(*, item, **kwargs):
    return item.metadata


def score_result(*, output, expected_output, **kwargs):
    scores = [
        {"name": "table_agreement", "value": float(output["action"] == output["table_action"])},
        {"name": "hindsight_match", "value": float(output["action"] == expected_output["hindsight"])},
        {"name": "asked", "value": float(output["action"] == "ask")},
    ]
    if output.get("future_backtest_evidence") is not None:
        scores.append({"name": "future_backtest_evidence", "value": float(output["future_backtest_evidence"]),
                       "comment": "The source forecaster saw backtest scores from the replay year or later."})
    return scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--farm", default="demo-mont-de-marsan")
    args = parser.parse_args()
    config = settings()
    client = Langfuse(public_key=config.langfuse_public_key, secret_key=config.langfuse_secret_key, base_url=config.langfuse_host)
    rows = episodes(args.farm)
    if not rows:
        raise ValueError("no existing traced agent runs found")
    audit_evidence(client, rows)
    publish(client, rows)
    result = client.get_dataset(DATASET).run_experiment(
        name="existing-agent-replays", description="Scores recorded agent results; source traces are linked from each dataset item.",
        task=recorded_result, evaluators=[score_result], max_concurrency=4,
    )
    client.flush()
    print(f"Dataset: {DATASET}; episodes: {len(rows)}; experiment: {result.experiment_url}")


if __name__ == "__main__":
    main()
