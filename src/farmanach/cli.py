from __future__ import annotations

import argparse
import time
from collections.abc import Sequence
from datetime import date
from pathlib import Path

SCHEMA_FILES = ("sql/001_schema.sql", "sql/002_asks_outbox_updated_at.sql", "sql/130_decisions_watered_on.sql")

REGION_SQL = """
SELECT if(c.region = '', 'outside the region outlines', c.region) AS region, count() AS cells, countIf(f.p_below_trigger > %(ratio)s) AS at_risk
FROM {database}.forecasts AS f
LEFT JOIN (SELECT cell_id, region FROM {database}.cells FINAL) AS c ON c.cell_id = f.cell_id
WHERE f.run_id = %(run)s AND f.lead_day = %(lead)s
GROUP BY region
ORDER BY at_risk DESC, region
"""


def parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"{text!r} is not a date; use YYYY-MM-DD") from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="farmanach")
    commands = parser.add_subparsers(dest="command", required=True)

    sweep = commands.add_parser("sweep", help="forecast every cell for one date and store the result")
    sweep.add_argument("--cutoff", type=parse_date, required=True)
    sweep.add_argument("--model-size", default="5M")
    sweep.add_argument("--lead", type=int, default=7)

    backtest = commands.add_parser("backtest", help="forecast a season's dates, then score them in SQL")
    backtest.add_argument("--season", type=int, help="score 1 May to 30 June of this year into backtest_scores")
    backtest.add_argument("--first", type=parse_date, help="first cutoff of a free window (a holdout); with --last, scores are printed and saved, not stored")
    backtest.add_argument("--last", type=parse_date, help="last cutoff of a free window")
    backtest.add_argument("--model-size", default="5M")
    backtest.add_argument("--step-days", type=int, default=2)
    backtest.add_argument("--score-only", action="store_true")
    backtest.add_argument("--resume", action="store_true", help="skip cutoffs that already hold a national forecast")
    backtest.add_argument("--out", help="markdown file for the window's tables (default experiments/holdout-<first>-<last>.md)")

    commands.add_parser("init-db", help="create the database and tables in the ClickHouse that .env points at")

    seed = commands.add_parser("seed", help="load the demo farm's seed rows")
    seed.add_argument("--force", action="store_true")

    table = commands.add_parser("table", help="apply the table rule to one farm for one date")
    table.add_argument("--farm", required=True)
    table.add_argument("--cutoff", type=parse_date, required=True)
    table.add_argument("--model-size", default="5M")

    desk = commands.add_parser("desk", help="run the agents on one farm for one date and print the decision")
    desk.add_argument("--farm", required=True)
    desk.add_argument("--cutoff", type=parse_date, required=True)
    desk.add_argument("--mode", default="agents", choices=("agents", "agents_no_critic"))

    inbox = commands.add_parser("clear-inbox", help="close a farm's open asks and pending work orders, before a demo")
    inbox.add_argument("--farm", required=True)
    return parser


def run_sweep(args: argparse.Namespace) -> None:
    from farmanach.config import settings
    from farmanach.core.runbook import load_runbook
    from farmanach.db import query_rows
    from farmanach.forecast.service import forecast_cutoff

    started = time.monotonic()
    run_id = forecast_cutoff(args.cutoff, model_size=args.model_size)
    print(f"run {run_id} stored in {time.monotonic() - started:.1f} s")
    ratio = load_runbook().cost_loss_ratio
    rows = query_rows(REGION_SQL.format(database=settings().clickhouse_database), {"ratio": ratio, "run": run_id, "lead": args.lead})
    print(f"cells with more than a {ratio:.0%} chance of being below the trigger in {args.lead} days:")
    for row in rows:
        print(f"  {row['region']}: {row['at_risk']} of {row['cells']}")


def run_backtest_command(args: argparse.Namespace) -> None:
    from farmanach.forecast.backtest import run_backtest, score

    if args.first or args.last:
        run_window_command(args)
        return
    if args.season is None:
        raise SystemExit("backtest needs --season YEAR, or --first and --last for a free window")
    if args.score_only:
        score(args.season, args.model_size)
    else:
        run_backtest(args.season, model_size=args.model_size, step_days=args.step_days, resume=args.resume)
    print(f"backtest_scores updated for season {args.season}, model {args.model_size}")


def window_report(first: date, last: date, model_size: str, rows: list[dict], regions: list[dict], seconds: float | None) -> str:
    from farmanach.forecast.report import region_table, season_table

    timing = f" Forecast and scoring took {seconds / 60:.1f} min." if seconds else ""
    return (
        f"# Holdout {first} to {last}\n\n"
        f"Timestral {model_size}, history only, all cells, one cutoff every second day; scored against what SIM2 recorded, "
        f"next to persistence (the soil stays as it is).{timing}\n\n{season_table(rows)}\n\n## By region, 7 days ahead\n\n{region_table(regions)}\n"
    )


def run_window_command(args: argparse.Namespace) -> None:
    from farmanach.forecast.backtest import forecast_window, score_window
    from farmanach.forecast.report import LEADS, region_rows

    if not (args.first and args.last) or args.first > args.last:
        raise SystemExit("a free window needs --first and --last, with --first on or before --last")
    started = time.monotonic()
    if not args.score_only:
        forecast_window(args.first, args.last, args.model_size, step_days=args.step_days, resume=args.resume)
    rows = [row for row in score_window(args.first, args.last, args.model_size) if row["lead_day"] in LEADS]
    regions = region_rows(args.first.year, args.model_size, first=args.first, last=args.last)
    report = window_report(args.first, args.last, args.model_size, rows, regions, None if args.score_only else time.monotonic() - started)
    out = Path(args.out or f"experiments/holdout-{args.first}-{args.last}.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(report)
    print(f"saved to {out}")


def run_table_command(args: argparse.Namespace) -> None:
    from farmanach.core.table_run import run_table

    print(run_table(args.farm, args.cutoff, model_size=args.model_size))


def schema_paths(root: Path) -> list[Path]:
    paths = [root / name for name in SCHEMA_FILES]
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"run this from the repository root; missing {missing}")
    return paths


def run_init_db(args: argparse.Namespace) -> None:
    from farmanach.db import apply_sql_file

    for path in schema_paths(Path.cwd()):
        print(f"{path.name}: {apply_sql_file(path)} statements")


def run_seed(args: argparse.Namespace) -> None:
    from farmanach.seed import load

    counts = load(force=args.force)
    if not counts:
        print("seed rows are already present; pass --force to load them again")
    for table_name, count in counts.items():
        print(f"{table_name}: {count} rows")


def run_desk(args: argparse.Namespace) -> None:
    from farmanach.desk.run import run_farm

    result = run_farm(args.farm, args.cutoff, mode=args.mode)
    print(f"{result.action} (cost-loss rule: {result.rule_action}, table: {result.table_action})")
    print(f"reason: {result.reason}")
    print(f"message: {result.title}. {result.message}")
    print(f"run {result.run_id} | ask {result.ask_id} | work order {result.outbox_id}")
    print(f"trace: {result.trace_url}")


def run_clear_inbox(args: argparse.Namespace) -> None:
    from farmanach.desk.run import clear_inbox

    asks, orders = clear_inbox(args.farm)
    print(f"closed {asks} open asks and {orders} pending work orders")


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    handlers = {"sweep": run_sweep, "backtest": run_backtest_command, "table": run_table_command, "init-db": run_init_db, "seed": run_seed, "desk": run_desk, "clear-inbox": run_clear_inbox}
    handlers[args.command](args)
    return 0
