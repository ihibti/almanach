from __future__ import annotations

import argparse
import json
import time
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path

from farmanach.core.table_run import hindsight_action
from farmanach.db import query_rows
from farmanach.desk.run import run_farm

METHODS = {"table": "table_action", "rule": "rule_action", "agents": "action"}


def summarize(rows: Sequence[Mapping]) -> dict[str, dict]:
    summary = {}
    for method, column in METHODS.items():
        asks = [row for row in rows if row[column] == "ask"]
        decided = [row for row in rows if row[column] != "ask"]
        summary[method] = {
            "dates": len(rows),
            "asks": len(asks),
            "warranted_asks": sum(1 for row in asks if row["rule_action"] != row["hindsight"]),
            "decided": len(decided),
            "decided_right": sum(1 for row in decided if row[column] == row["hindsight"]),
            "decided_wrong": sum(1 for row in decided if row[column] != row["hindsight"]),
        }
    return summary


def summary_table(summary: Mapping[str, Mapping]) -> str:
    labels = {"table": "Table with the undecided band", "rule": "Cost-loss rule, never asks", "agents": "Agents"}
    lines = ["| Method | Dates | Decided right | Decided wrong | Asks | Asks where the rule alone was wrong |", "|---|---:|---:|---:|---:|---:|"]
    for method, row in summary.items():
        lines.append(f"| {labels[method]} | {row['dates']} | {row['decided_right']} | {row['decided_wrong']} | {row['asks']} | {row['warranted_asks']} |")
    return "\n".join(lines)


def seed_cutoffs(farm_id: str) -> list[date]:
    rows = query_rows("SELECT DISTINCT cutoff FROM farmanach.decisions WHERE farm_id = %(farm)s AND source = 'table' ORDER BY cutoff", {"farm": farm_id})
    return [row["cutoff"] for row in rows]


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--farm", default="demo-mont-de-marsan")
    parser.add_argument("--mode", default="agents")
    parser.add_argument("--shard", default="0/1")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    index, shards = (int(part) for part in args.shard.split("/"))
    out = Path(args.out)
    for cutoff in seed_cutoffs(args.farm)[index::shards]:
        started = time.time()
        try:
            result = run_farm(args.farm, cutoff, mode=args.mode, record_actions=False)
            row = {"cutoff": cutoff.isoformat(), "action": result.action, "rule_action": result.rule_action, "table_action": result.table_action, "hindsight": hindsight_action(args.farm, cutoff), "run_id": result.run_id, "trace_id": result.trace_id, "cost_usd": result.cost_usd, "seconds": round(time.time() - started, 1)}
        except Exception as error:
            row = {"cutoff": cutoff.isoformat(), "error": f"{type(error).__name__}: {error}"[:300], "seconds": round(time.time() - started, 1)}
        with out.open("a") as handle:
            handle.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
