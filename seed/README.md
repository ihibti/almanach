# Seed data

Real rows for one demo farm, so the agents and the page can be built before the national tables exist.

| File | Rows | What |
|---|---:|---|
| `farms.jsonl` | 1 | The demo farm. The reel capacity (12 ha a day) is synthetic and flagged. |
| `plots.jsonl` | 20 | Declared maize parcels (141.38 ha) around Mont-de-Marsan, from the 2023 public parcel register. The register has no farm id: grouping them into one farm is ours. |
| `cells.jsonl` | 4 | The SIM2 cells those parcels fall in, with soil constants fitted on the last 365 days. |
| `sim2_daily.jsonl` | 5,736 | Météo-France SIM2 for those cells, 2023-01-01 to 2026-12-04. |
| `forecasts.jsonl` | 4,256 | Timestral 5M and 28M, history only, every second day from 2025-05-01 to 2025-07-14, 14 leads. `run_id` starts with `seed-`. |
| `decisions.jsonl` | 760 | The table rule on the 28M forecasts for each of those 38 dates, one row per plot (`source = 'table'`): 18 wait, 7 ask, 13 start. |

## Load it

Into the ClickHouse your `.env` points at, after `sql/001_schema.sql` and `sql/130_decisions_watered_on.sql` are applied:

```
uv run python -m farmanach.seed
```

It does nothing if seed rows are already there; `--force` loads them again.
The SIM2 rows are skipped when `sim2_daily` already holds data, so the seed never duplicates the national load.

Into a local ClickHouse binary without a server, one table at a time:

```
./clickhouse local --path ./chdata -q "INSERT INTO farmanach.forecasts FORMAT JSONEachRow" < seed/forecasts.jsonl
```

## What happens on this farm in 2025

The soil index falls below the maize trigger (0.45) on 28 and 29 June.

| Forecast made on | Highest chance over the 4 cells of being below the trigger 7 days later (28M) |
|---|---:|
| 14 and 16 June | under 0.01 |
| 18 June | 0.07 |
| 20 June | 0.46 |
| 22 June | 0.55 |
| 24 June | 0.67 |

So the dates worth replaying are 18 June (too early to tell) and 20 June (the chance jumps, 8 days before the real crossing), not a date in May.

## Rebuild

`seed/build.py` reads the yearly SIM2 files and the saved parcel response, and runs Timestral locally. Run it with `--help` for its arguments.
