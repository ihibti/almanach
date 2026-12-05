# Farmanach Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A grower's assistant that says when to start irrigating maize: Timestral forecasts root-zone water, Mistral Large 4 agents prescribe, ClickHouse stores everything, Langfuse traces everything.

**Architecture:** ClickHouse tables are the only interface between the five workstreams. A forecast service fills `forecasts`; a pure decision core turns forecasts into decisions; agents call both through tools and write their outputs back; a small page lets the grower answer asks and approve work orders.

**Tech Stack:** Python 3.12, uv, pytest, `clickhouse-connect`, `timestral` (from `git+https://github.com/mistralai/timestral.git`), `mistralai`, `langfuse`, `streamlit`, `openpyxl`, `httpx`, `python-dotenv`.

**Spec:** `docs_and_plans/work/doing/2026-12-05-farmanach-design.md`. Evidence: `docs_and_plans/guides/scenario-experiments.md`. Thresholds: `docs_and_plans/guides/agronomic-runbook.md`. Data: `docs_and_plans/guides/data-sources.md`.

## Plan v2, settled on 2026-12-05 at 13:42

This section overrides plan v1 below wherever they differ. It comes out of the review in issues #1 to #7 of the repository.

### Owners

| Stream | Owner | Issue |
|---|---|---|
| A: data, including rain forecasts | Aleko | #4 |
| B and C: forecast, backtest, decision core, seed | team lead | #5 |
| D: agents and Langfuse | Rayane | #6 |
| E: grower's page, demo, submission | Henrique | #7 |

### What changed from v1

1. **Seed data exists.** `seed/` holds real rows for the demo farm; `uv run python -m farmanach.seed` loads them. D and E build on it from the first minute.
2. **Rain forecasts moved from E to A** (task E1). The four demo cells and the 2025 season come first.
3. **Cut:** Céré'Obs maize stage (A3). Nothing in the must-have list reads it.
4. **`sim2_daily` is a plain `MergeTree` partitioned by year** (`sql/011_sim2_mergetree.sql`, stream A). A year is loaded by dropping its partition and inserting. Readers never use `FINAL` on it.
5. **Demo dates are 18 and 20 June 2025**, not 21 May. On the demo farm the soil index crosses the trigger on 28 and 29 June. On 18 June the table rule asks (chance 0.30 over the round); on 20 June it starts (0.50).
6. **The ask decision.** The table rule keeps its band of 0.15 as the scored baseline. The agents' critic uses `reading_sensitivity`: it forecasts again with the day's soil index moved down and up by 0.05 and asks only if the action changes. On the demo farm that gives no ask on 8 June (0.14, 0.00, 0.00), an ask on 18 June (0.40 start, 0.30 start, 0.04 wait) and no ask on 24 June (0.87, 0.70, 0.21, all start). The what-if forecasts are stored with `anchored_by = 'what-if:±0.05'`.
7. **`decisions.start_date` is the day the round starts; the new `decisions.watered_on` is the day the reel finishes that plot** (`sql/130_decisions_watered_on.sql`).
8. **`asks` and `outbox` get `updated_at`** (`sql/002_asks_outbox_updated_at.sql`). A status change is a re-insert of the whole row; readers use `FINAL` or `argMax(..., updated_at)`.
9. **Analog years** (A4) are the first stretch item of stream A, restricted to 15 days around the day of year.
10. **Pushing:** SSH to GitHub times out on the venue network. Push over HTTPS.

### Already on `main` (85 tests pass)

| Plan task | State |
|---|---|
| S1 skeleton and schema | done |
| C1 probability from quantiles | done |
| C2 runbook, decision rule, crossing dates | done |
| C3 round planner, probe conversion | done |
| C4 parcels, table decisions, hindsight | done, except `create_farm` from a new polygon (stretch) |
| B1 forecast service, with reading overrides | done, checked against a local ClickHouse server |
| B3 scoring in SQL, against persistence | done on the seed; checked against a Python reference |
| B4 command line (`farmanach sweep`, `backtest`, `table`) | done |
| Reading sensitivity for the ask decision | done |

### Must-have, with times

| Time | Stream | What |
|---|---|---|
| 13:50 | lead or E | Shared ClickHouse service, Langfuse project and Mistral key exist (#3). If not, everyone runs a local ClickHouse with the seed. |
| 14:05 | A | `sim2_daily` 2022 to 2026 and `cells` with soil constants on the shared service; 1958 to 2021 loading in the background |
| 14:20 | A | Rain forecasts for the four demo cells, 2025 |
| 14:20 | D | First traced agent run on the demo farm for 2025-06-18, on the seed |
| 14:20 | E | Page shows the plots, the forecast range and the table decision for 18 and 20 June, on the seed |
| 14:30 | BC | National sweep for the 2025 dates stored; scores for 2025 in `backtest_scores` |
| 14:40 | D, E | Whole loop on 18 June: agent run, ask, answer with a reading, work order, approval on the page |
| 14:50 | BC | 2026 holdout swept and scored |
| 16:00 | all | Feature stop. The demo script is final. |
| 16:15 | lead | Freeze. Video recorded on the team lead's machine. |
| 16:30 | lead | Hard stop: repository, video and Langfuse link submitted (target 16:25). |

### Stretch, in this order

1. D: three Langfuse experiments on 30 episodes (table rule, agents, agents without the critic).
2. A: analog years over the full history.
3. A then BC: rain forecast as a Timestral covariate on 300 cells.
4. BC: season 2024 and the 28M model in the backtest.
5. E: national map of cells at risk within 7 days.

### Open at the time of settling

- Streams D and E had not posted a review at 13:42. Their proposed scope in #6 and #7 stands; changes go through a `REQUEST` or a `PROPOSAL` in the issues.
- Nobody had created the shared ClickHouse service, the Langfuse project or the Mistral key (#3).

## Global Constraints

- Every forecast number comes from Timestral. Other methods appear only as baselines.
- Raw data, every forecast and every agent output land in ClickHouse, database `farmanach`.
- Every agent run has a Langfuse trace; its id is stored with the decision.
- Data is real. Only equipment is synthetic, and it is flagged `equipment_synthetic = 1`.
- Thresholds and costs come only from `runbook/maize_irrigation.toml`, which copies the runbook guide and keeps the source URLs.
- Nothing leaves `outbox` without the grower's approval.
- No inline comments in code. No AI attribution in commit messages.
- One commit per task, pushed to `main` after `git pull --rebase`.
- Secrets live in `.env`, never in the repository.
- `cell_id = LAMBX * 100000 + LAMBY` (UInt32). `plot_id` is `"<rpg_year>-<id_parcel>"`.
- Quantile arrays hold 21 values at levels 0.01, 0.05, 0.10 … 0.95, 0.99. In ClickHouse the median is `quantiles[11]`, q10 is `quantiles[3]`, q90 is `quantiles[19]`.
- Maize trigger: `swi <= 0.45`. Cost-loss ratio: 40 / 250 = 0.16. Undecided band: 0.15. Review interval: 3 days.

## Review Focus

1. **Quantiles with ties, or a threshold outside their range.** `prob_below` returns 0.005 or 0.995 at the ends and never NaN. Test in C1.
2. **A cutoff with fewer than 730 days of history, or a gap.** The forecast service left-pads with NaN and still forecasts. Test in B1.
3. **A probe reading typed as a percentage (25 instead of 0.25) or outside the physical range.** `volumetric_to_swi` raises `ValueError` with a message the page can show. Test in C3.
4. **A parcel whose nearest SIM2 cell is far away** (coast, border). The mapping rejects parcels more than 12 km from any cell. Test in C4.
5. **The model returns malformed JSON or cites a threshold that is not in the runbook.** The orchestrator retries once, then escalates to the grower instead of deciding. Test in D2.

---

## Shared setup (whoever starts first; 15 minutes)

### Task S1: Project skeleton and schema

**Files:**
- Create: `pyproject.toml`, `.env.example`, `src/farmanach/__init__.py`, `src/farmanach/config.py`, `src/farmanach/db.py`, `sql/001_schema.sql`, `tests/test_config.py`

**Interfaces:**
- Produces: `farmanach.config.settings(env: Mapping[str, str] | None = None)` (defaults to the process environment after loading `.env`) returning a frozen dataclass with `clickhouse_host`, `clickhouse_port`, `clickhouse_user`, `clickhouse_password`, `clickhouse_database` (default `"farmanach"`), `mistral_api_key`, `orchestrator_model`, `subagent_model`, `langfuse_public_key`, `langfuse_secret_key`, `langfuse_host`, `models_dir` (default `"models"`).
- Produces: `farmanach.db.client()` returning a `clickhouse_connect` client; `farmanach.db.query_rows(sql: str, params: dict | None = None) -> list[dict]`; `farmanach.db.insert_rows(table: str, rows: list[dict]) -> None`.
- Produces: the tables below.

Steps 1 to 3 and the schema file are done (commit "Add project skeleton"): `uv sync` then `uv run pytest -q` gives 7 passing tests. `farmanach.db.apply_sql_file("sql/001_schema.sql")` applies the schema. What remains is copying `.env.example` to `.env`, filling it, and applying the schema to the service.

- [x] **Step 1:** `uv init --package --python 3.12`, add the dependencies from Tech Stack, add `pytest` as a dev dependency.
- [x] **Step 2:** Write `.env.example` with `CLICKHOUSE_HOST`, `CLICKHOUSE_PORT`, `CLICKHOUSE_USER`, `CLICKHOUSE_PASSWORD`, `CLICKHOUSE_DATABASE`, `MISTRAL_API_KEY`, `MISTRAL_ORCHESTRATOR_MODEL`, `MISTRAL_SUBAGENT_MODEL`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`, `TIMESTRAL_MODELS_DIR`. Take the Mistral Large 4 model id from `docs.mistral.ai/models/mistral-large-4-0.md`.
- [x] **Step 3:** Write `tests/test_config.py::test_settings_reads_env` (pass a dict, assert each field) and `test_database_defaults_to_farmanach`. Run `uv run pytest tests/test_config.py -q`; expect failure, implement `config.py`, expect pass.
- [ ] **Step 4:** Write `sql/001_schema.sql` exactly as below and apply it to the service.
- [ ] **Step 5:** Commit.

```sql
CREATE DATABASE IF NOT EXISTS farmanach;

CREATE TABLE IF NOT EXISTS farmanach.sim2_daily (
  cell_id UInt32, date Date,
  prenei Float32, preliq Float32, t Float32, ff Float32, q Float32, dli Float32, ssi Float32, hu Float32,
  evap Float32, etp Float32, pe Float32, swi Float32, sswi_10j Nullable(Float32), drainc Float32, runc Float32,
  resr_neige Float32, resr_neige6 Float32, hteurneige Float32, hteurneige6 Float32, hteurneigex Float32,
  snow_frac Float32, ecoulement Float32, wg_racine Float32, wgi_racine Float32, tinf_h Float32, tsup_h Float32
) ENGINE = ReplacingMergeTree ORDER BY (cell_id, date);

CREATE TABLE IF NOT EXISTS farmanach.cells (
  cell_id UInt32, lambx UInt32, lamby UInt32, lat Float64, lon Float64, region LowCardinality(String),
  wilting_point Float32, field_capacity Float32
) ENGINE = ReplacingMergeTree ORDER BY cell_id;

CREATE TABLE IF NOT EXISTS farmanach.cereobs_weekly (
  crop LowCardinality(String), region LowCardinality(String), week String,
  semis Nullable(Float32), levee Nullable(Float32), stade_6_8_feuilles Nullable(Float32),
  floraison Nullable(Float32), recolte Nullable(Float32), raw String
) ENGINE = ReplacingMergeTree ORDER BY (crop, region, week);

CREATE TABLE IF NOT EXISTS farmanach.analog_years (
  cell_id UInt32, cutoff Date, analog_year UInt16, distance Float32, days_to_trigger Nullable(UInt16)
) ENGINE = ReplacingMergeTree ORDER BY (cutoff, cell_id, analog_year);

CREATE TABLE IF NOT EXISTS farmanach.nwp_previous_runs (
  cell_id UInt32, valid_date Date, variable LowCardinality(String), lead_day UInt8, value Nullable(Float32)
) ENGINE = ReplacingMergeTree ORDER BY (variable, cell_id, valid_date, lead_day);

CREATE TABLE IF NOT EXISTS farmanach.farms (
  farm_id String, name String, reel_ha_per_day Float32, equipment_synthetic UInt8 DEFAULT 1
) ENGINE = ReplacingMergeTree ORDER BY farm_id;

CREATE TABLE IF NOT EXISTS farmanach.plots (
  plot_id String, farm_id String, cell_id UInt32, area_ha Float32, crop_code LowCardinality(String),
  rpg_year UInt16, lat Float64, lon Float64
) ENGINE = ReplacingMergeTree ORDER BY (farm_id, plot_id);

CREATE TABLE IF NOT EXISTS farmanach.forecasts (
  run_id String, cell_id UInt32, variable LowCardinality(String), cutoff Date, target_date Date, lead_day UInt8,
  model_size LowCardinality(String), inputs LowCardinality(String), anchored_by String DEFAULT '',
  made_at DateTime DEFAULT now(), quantiles Array(Float32), trigger_value Float32, p_below_trigger Float32
) ENGINE = MergeTree ORDER BY (variable, inputs, model_size, cutoff, cell_id, lead_day);

CREATE TABLE IF NOT EXISTS farmanach.backtest_scores (
  season UInt16, lead_day UInt8, model_size LowCardinality(String), inputs LowCardinality(String),
  method LowCardinality(String), n UInt32, mae Float32, quantile_loss Nullable(Float32), coverage Nullable(Float32),
  onset_cases UInt32, onset_events UInt32, brier_skill Nullable(Float32), value Nullable(Float32), computed_at DateTime DEFAULT now()
) ENGINE = ReplacingMergeTree(computed_at) ORDER BY (season, lead_day, model_size, inputs, method);

CREATE TABLE IF NOT EXISTS farmanach.decisions (
  run_id String, farm_id String, plot_id String, cutoff Date, action LowCardinality(String), start_date Nullable(Date),
  probability Float32, cost_loss_ratio Float32, hinge_factor String, inputs String,
  source LowCardinality(String), trace_id String DEFAULT '', made_at DateTime DEFAULT now()
) ENGINE = MergeTree ORDER BY (cutoff, farm_id, source, run_id);

CREATE TABLE IF NOT EXISTS farmanach.agent_outputs (
  trace_id String, run_id String, agent LowCardinality(String), step UInt16, output String,
  model LowCardinality(String), tokens_in UInt32, tokens_out UInt32, cost_usd Float32, latency_ms UInt32, at DateTime DEFAULT now()
) ENGINE = MergeTree ORDER BY (run_id, step);

CREATE TABLE IF NOT EXISTS farmanach.asks (
  ask_id String, run_id String, plot_id String, kind LowCardinality(String), reason String,
  status LowCardinality(String), asked_at DateTime DEFAULT now(), value Nullable(Float32), answered_at Nullable(DateTime)
) ENGINE = ReplacingMergeTree(asked_at) ORDER BY ask_id;

CREATE TABLE IF NOT EXISTS farmanach.outbox (
  item_id String, run_id String, farm_id String, kind LowCardinality(String), payload String,
  status LowCardinality(String), decided_by String DEFAULT '', decided_at Nullable(DateTime),
  trace_id String DEFAULT '', created_at DateTime DEFAULT now()
) ENGINE = ReplacingMergeTree(created_at) ORDER BY item_id;
```

Value sets: `inputs` is `history` or `history+rain_fc`; `source` is `table`, `agents` or `agents_no_critic`; `action` is `start`, `wait` or `ask`; `asks.kind` is `probe_reading`, `stage_check` or `review`; `asks.status` is `open`, `answered` or `expired`; `outbox.status` is `pending`, `approved` or `rejected`.

**Checkpoints**

| Time | What must work |
|---|---|
| 13:30 | Schema applied; `sim2_daily` holds 2023 to 2026; one cutoff forecast stored for all cells; decision core tests pass |
| 14:15 | Table decisions for the demo farm; one traced agent run; rain forecasts loaded for tier 1 |
| 16:00 | Backtest table for three seasons; Langfuse experiments; approval page |
| 16:15 | Code freeze; record the video |
| 16:30 | Hard stop: submit the repository, the video and the Langfuse link |

---

## Stream A: Data

### Task A1: Load SIM2 server-side

**Files:** Create `sql/010_load_sim2.sql`, `src/farmanach/data/sim2.py`, `tests/data/test_sim2.py`

**Interfaces:**
- Produces: `farmanach.data.sim2.load_years(first: int, last: int) -> int` (rows inserted) and `load_latest() -> int`; both run `INSERT INTO farmanach.sim2_daily SELECT … FROM url(…)`.
- Produces: `farmanach.data.sim2.insert_statement(url: str) -> str`.

- [ ] **Step 1:** Test `test_insert_statement_maps_columns`: the statement contains `toUInt32(LAMBX) * 100000 + toUInt32(LAMBY)`, `toDate(parseDateTime(toString(DATE), '%Y%m%d'))`, `format_csv_delimiter = ';'` and the given URL. Run; expect failure.
- [ ] **Step 2:** Implement with the `CSVWithNames` format and the source URL pattern `https://meteofrance.s3.sbg.io.cloud.ovh.net/data/REF_CC/SIM/QUOT_SIM2_<year>.csv.gz`. One file per statement, so a failure costs one year.
- [ ] **Step 3:** Load 2023 to 2026, then `QUOT_SIM2_latest.csv.gz`. Verify: `SELECT count(), uniqExact(cell_id), min(date), max(date) FROM farmanach.sim2_daily FINAL` returns 9,892 cells and a maximum date of 2026-12-04.
- [ ] **Step 4:** Commit, tell the team the table is ready, then load 1958 to 2022 in the background.

If `url()` is refused by the service, download each file and insert through `clickhouse-connect` in batches of 500,000 rows.

The insert statement and the soil-constants query are validated on a local ClickHouse; copy them from `docs_and_plans/guides/data-sources.md`.

### Task A2: Cells, regions and soil constants

**Files:** Create `src/farmanach/data/cells.py`, `sql/020_cells_soil.sql`, `tests/data/test_cells.py`, `tests/fixtures/grid_sample.csv`

**Interfaces:**
- Produces: `cells` filled for all 9,892 cells. `region` is empty for cells outside the French region outlines.
- Produces: `farmanach.data.cells.parse_grid(text: str) -> list[dict]` with `cell_id`, `lambx`, `lamby`, `lat`, `lon`.

- [ ] **Step 1:** Test `test_parse_grid_decimal_commas`: the line `600;24010;48,3822;-4,96118` yields `cell_id == 60024010`, `lat == 48.3822`, `lon == -4.96118`. Run; expect failure; implement; expect pass.
- [ ] **Step 2:** Assign regions by point-in-polygon against `https://raw.githubusercontent.com/gregoiredavid/france-geojson/master/regions-version-simplifiee.geojson` (8,582 cells get a region).
- [ ] **Step 3:** `sql/020_cells_soil.sql` fits `swi` against `wg_racine` per cell over the last 365 days with `simpleLinearRegression(wg_racine, swi)`: `wilting_point = -b / k`, `field_capacity = (1 - b) / k`. Verify the medians are near 0.18 and 0.33.
- [ ] **Step 4:** Commit.

### Task A3: Céré'Obs maize

**Files:** Create `src/farmanach/data/cereobs.py`, `tests/data/test_cereobs.py`, `tests/fixtures/cereobs_maize_sample.xlsx`

**Interfaces:**
- Produces: `farmanach.data.cereobs.parse_regions(path: str) -> list[dict]` with `crop`, `region`, `week`, the stage columns, and `raw` (the row as JSON). Region names are normalised: `Grand-Est` → `Grand Est`, `Ile-de-France` → `Île-de-France`, `Pays-de-la-Loire` → `Pays de la Loire`.
- Produces: `cereobs_weekly` filled for the maize workbook.

- [ ] **Step 1:** Open the maize workbook's sheet `Données régions` and read its header (row 6, columns start at B). Adjust the stage columns of `cereobs_weekly` if the maize stages differ from the schema, and say so in the commit.
- [ ] **Step 2:** Test `test_parse_normalises_region_names` and `test_parse_keeps_empty_cells_as_none` on the fixture. Run; fail; implement; pass.
- [ ] **Step 3:** Load and commit.

### Task A4: Analog years

**Files:** Create `sql/030_analog_years.sql`, `src/farmanach/data/analogs.py`, `tests/data/test_analogs.py`

**Interfaces:**
- Produces: `farmanach.data.analogs.fill(cutoff: date, k: int = 10) -> int` writing `analog_years`. For each cell it keeps the `k` earlier years closest in `|swi(day) − swi_now| + |Δ7(day) − Δ7_now|`, where `Δ7` is the change over the previous 7 days, and records how many days later that year reached 0.45 (`NULL` if not within 30 days).
- Consumed by B3 as a baseline: the analog probability of reaching the trigger within `d` days is `countIf(days_to_trigger <= d) / count()`.

- [ ] **Step 1:** Test `test_distance_sql_names_both_terms` on the generated statement. Run; fail; implement; pass.
- [ ] **Step 2:** Run for one cutoff; verify 10 rows per cell. Commit.

---

## Stream B: Forecast and backtest

Start from the spike scripts (`exp.py`, `exp2.py`); the team lead has their location.

### Task B1: Forecast service

**Files:** Create `src/farmanach/forecast/service.py`, `src/farmanach/forecast/windows.py`, `tests/forecast/test_windows.py`

**Interfaces:**
- Consumes: `sim2_daily`, `farmanach.core.quantiles.prob_below` (C1; until it lands, a local copy with the same tests).
- Produces: `forecast_cutoff(cutoff: date, model_size: str = "5M", inputs: str = "history", horizon: int = 14, context_days: int = 730, cell_ids: Sequence[int] | None = None, overrides: Mapping[int, float] | None = None, anchored_by: str = "") -> str`, returning the `run_id` of the rows written to `forecasts` (`variable = "swi"`, `trigger_value = 0.45`). `overrides` replaces the cutoff day's `swi` for the given cells, which is how a grower's reading enters.
- Produces: `windows.left_pad(series: np.ndarray, length: int) -> np.ndarray`.

- [ ] **Step 1:** Tests: `test_left_pad_fills_with_nan` (a 3-value series padded to 5 gives two NaN then the values) and `test_left_pad_keeps_last_values_when_longer`. Run; fail; implement; pass.
- [ ] **Step 2:** Implement `forecast_cutoff`: read each cell's `swi` for the `context_days` ending at the cutoff with one grouped query, pad, forecast in batches of 512 with `TimestralForecaster.from_pretrained(f"{models_dir}/Timestral-{model_size}")`, insert one row per cell and lead.
- [ ] **Step 3:** Run for cutoff 2025-05-21 on all cells. Verify `SELECT count(), uniqExact(cell_id) FROM farmanach.forecasts WHERE cutoff = '2025-05-21'` gives 138,488 rows and 9,892 cells, in under a minute on the 5M model.
- [ ] **Step 4:** Commit.

### Task B4: The sweep command

**Files:** Create `src/farmanach/cli.py`, `tests/test_cli.py`

**Interfaces:**
- Produces: `uv run farmanach sweep --cutoff YYYY-MM-DD [--model-size 5M]`: runs `forecast_cutoff` for all cells and prints the run id, the duration, and the number of cells whose `p_below_trigger` at lead 7 exceeds 0.16, by region.
- Produces: `uv run farmanach backtest --season YYYY`, calling `run_backtest`.

- [ ] **Step 1:** Test `test_sweep_parses_cutoff` and `test_bad_date_exits_with_message`. Run; fail; implement with `argparse`; pass. Commit.

### Task B2: Rain forecast as a covariate

**Files:** Modify `src/farmanach/forecast/service.py`; create `tests/forecast/test_covariates.py`

**Interfaces:**
- Consumes: `nwp_previous_runs` with `variable = "precipitation"` (E1).
- Produces: `inputs = "history+rain_fc"`. The known covariate holds lead-1 forecast values over the past and the lead-`k` value for target day `k`; forecast values are used throughout, never observed rain.
- Produces: `build_known_covariate(lead1_past: np.ndarray, by_lead_future: np.ndarray) -> np.ndarray` of shape `(1, T + H)`.

- [ ] **Step 1:** Test `test_known_covariate_concatenates_past_then_leads`. Run; fail; implement; pass.
- [ ] **Step 2:** Forecast the tier 1 cells with the 28M model for the same cutoffs as B3. Commit.

### Task B3: Backtest in SQL

**Files:** Create `sql/040_backtest.sql`, `src/farmanach/forecast/backtest.py`, `tests/forecast/test_backtest_sql.py`

**Interfaces:**
- Produces: `run_backtest(season: int, model_size: str = "5M", inputs: str = "history", step_days: int = 2) -> None`: forecasts every cutoff from 1 May to 30 June, then fills `backtest_scores`.
- Produces: rows with `method` in `timestral`, `persistence`, `analog`.

Definitions, all computed in SQL by joining `forecasts` to `sim2_daily` on `(cell_id, target_date)`:
- `mae`: mean of `abs(quantiles[11] − swi)`; for persistence, `abs(swi_at_cutoff − swi)`.
- `coverage`: share with `quantiles[3] <= swi <= quantiles[19]`.
- `quantile_loss`: mean over the 21 levels of `greatest(l * (swi − q), (l − 1) * (swi − q))`.
- Onset cases: `swi_at_cutoff > 0.45`. Event: `swi <= 0.45` on the target date.
- `brier_skill`: `1 − avg((p − e)²) / avg((s − e)²)`, `s` being the event rate.
- `value`: `(least(0.16, s) − avg(if(p > 0.16, 0.16, e))) / (least(0.16, s) − 0.16 * s)`.

- [ ] **Step 1:** Test `test_value_formula_on_three_rows`: with `(p, e)` = `(0.9, 1)`, `(0.05, 0)`, `(0.05, 1)` the value is `(0.16 − 0.3867) / (0.16 − 0.1067)`, about −4.25 (acting on one, missing one). Run against ClickHouse with a `VALUES` table; fail; implement; pass.
- [ ] **Step 2:** Run seasons 2025 and 2024, then 2026 last. Expect, on the 5M model at 7 days, an error near 0.050 against persistence near 0.064 for 2026.
- [ ] **Step 3:** Export the table to `docs_and_plans/guides/backtest-results.md` with the worst five regions by error. Commit.

---

## Stream C: Decision core

### Task C1: Probability from quantiles

**Files:** Create `src/farmanach/core/quantiles.py`, `tests/core/test_quantiles.py`

**Interfaces:**
- Produces: `QUANTILE_LEVELS: tuple[float, ...]` (21 values) and `prob_below(quantiles: Sequence[float], threshold: float) -> float`: linear interpolation of the level at the threshold, 0.005 below the first quantile, 0.995 above the last, `ValueError` on NaN or a length other than 21.

- [ ] **Step 1:** Write the tests. Let `q = [0.30 + 0.01 * i for i in range(21)]`.

```python
def test_at_a_knot(): assert prob_below(q, 0.40) == pytest.approx(0.50)
def test_between_knots(): assert prob_below(q, 0.305) == pytest.approx(0.03)
def test_below_range(): assert prob_below(q, 0.29) == 0.005
def test_above_range(): assert prob_below(q, 0.51) == 0.995
def test_all_tied():
    tied = [0.45] * 21
    assert prob_below(tied, 0.44) == 0.005
    assert prob_below(tied, 0.46) == 0.995
    assert 0.01 <= prob_below(tied, 0.45) <= 0.99
def test_nan_rejected():
    with pytest.raises(ValueError): prob_below([float("nan")] * 21, 0.4)
```

- [ ] **Step 2:** Run `uv run pytest tests/core/test_quantiles.py -q`; expect failure. Implement. Expect pass. Commit.

### Task C2: Runbook and the decision rule

**Files:** Create `runbook/maize_irrigation.toml`, `src/farmanach/core/runbook.py`, `src/farmanach/core/decision.py`, `tests/core/test_decision.py`

**Interfaces:**
- Produces: `load_runbook() -> Runbook` with `trigger_swi = 0.45`, `pass_cost_eur_ha = 40.0`, `pass_loss_eur_ha = 250.0`, `band = 0.15`, `review_days = 3`, `critical_window`, and `sources: dict[str, str]` holding the URL behind each value.
- Produces: `cost_loss_ratio(cost: float, loss: float) -> float`; `decide(probability: float, ratio: float, band: float = 0.15) -> Literal["start", "wait", "ask"]`; `crossing_date_range(cutoff: date, p_by_lead: Sequence[float]) -> CrossingRange` with `earliest`, `median`, `latest` as the first lead days where the probability reaches 0.10, 0.50 and 0.90 (`None` if never).

- [ ] **Step 1:** Write the tests.

```python
def test_ratio(): assert cost_loss_ratio(40, 250) == pytest.approx(0.16)
def test_start(): assert decide(0.40, 0.16) == "start"
def test_wait(): assert decide(0.005, 0.16) == "wait"
def test_ask(): assert decide(0.20, 0.16) == "ask"
def test_crossing_range():
    r = crossing_date_range(date(2025, 5, 20), [0.0, 0.05, 0.12, 0.30, 0.55, 0.80, 0.95])
    assert (r.earliest, r.median, r.latest) == (date(2025, 5, 23), date(2025, 5, 25), date(2025, 5, 27))
def test_crossing_never():
    r = crossing_date_range(date(2025, 5, 20), [0.0] * 14)
    assert (r.earliest, r.median, r.latest) == (None, None, None)
def test_runbook_values_have_sources():
    rb = load_runbook()
    assert rb.trigger_swi == 0.45 and all(rb.sources[k].startswith("https://") for k in ("trigger_swi", "pass_cost_eur_ha", "pass_loss_eur_ha"))
```

- [ ] **Step 2:** Run; fail. Implement: `decide` returns `start` when `probability >= ratio + band`, `wait` when `probability <= ratio - band`, otherwise `ask`. Pass. Commit.

### Task C3: Round planner and probe conversion

**Files:** Create `src/farmanach/core/round.py`, `src/farmanach/core/probe.py`, `tests/core/test_round.py`, `tests/core/test_probe.py`

**Interfaces:**
- Produces: `PlotForecast(plot_id: str, area_ha: float, p_by_lead: tuple[float, ...])`.
- Produces: `watering_offsets(areas_ha: Sequence[float], reel_ha_per_day: float) -> list[int]`: the 0-based day of the round on which each plot is finished.
- Produces: `farm_decision(plots: Sequence[PlotForecast], reel_ha_per_day: float, ratio: float, band: float = 0.15, review_days: int = 3) -> FarmDecision` with `action`, `probability`, `hinge_plot_id`, `order`, `offsets`.
- Produces: `volumetric_to_swi(reading: float, wilting_point: float, field_capacity: float) -> float`.

Rule: plots are ordered by the first lead where their probability reaches 0.5 (never last; ties by higher final probability). If the round is delayed by `review_days`, plot `i` is reached on lead `min(H, review_days + 1 + offset_i)`; its risk is the highest probability up to that lead. The farm's probability is the highest risk, and the hinge plot is the one that carries it.

- [ ] **Step 1:** Write the tests.

```python
def test_offsets(): assert watering_offsets([10, 10, 10], 12) == [0, 1, 2]
def test_farm_asks_on_the_rising_plot():
    a = PlotForecast("A", 10, tuple([0.0] * 14))
    b = PlotForecast("B", 10, tuple(0.02 * k for k in range(1, 15)))
    d = farm_decision([a, b], reel_ha_per_day=10, ratio=0.16)
    assert d.order == ["B", "A"] and d.hinge_plot_id == "B"
    assert d.probability == pytest.approx(0.08) and d.action == "ask"
def test_farm_starts_when_a_plot_is_likely_dry():
    b = PlotForecast("B", 10, tuple([0.5] * 14))
    assert farm_decision([b], 10, 0.16).action == "start"
def test_probe_conversion(): assert volumetric_to_swi(0.25, 0.18, 0.33) == pytest.approx(0.4667, abs=1e-4)
def test_probe_percent_rejected():
    with pytest.raises(ValueError, match="fraction"): volumetric_to_swi(25, 0.18, 0.33)
def test_probe_bad_soil_constants():
    with pytest.raises(ValueError): volumetric_to_swi(0.25, 0.33, 0.18)
```

- [ ] **Step 2:** Run; fail. Implement; readings outside 0.02 to 0.60 raise `ValueError` whose message contains "fraction". Pass. Commit.

### Task C4: Real parcels and table decisions

**Files:** Create `src/farmanach/data/rpg.py`, `src/farmanach/core/table_run.py`, `tests/data/test_rpg.py`, `tests/fixtures/rpg_mont_de_marsan.json`

**Interfaces:**
- Produces: `fetch_maize_parcels(polygon: dict, year: int = 2023) -> list[Parcel]` calling `https://apicarto.ign.fr/api/rpg/v2` with `code_cultu=MIS`; `Parcel` has `plot_id`, `area_ha`, `lat`, `lon` (centroid).
- Produces: `nearest_cell(lat: float, lon: float, cells: Sequence[dict], max_km: float = 12.0) -> int`, raising `ValueError` when no cell is within `max_km`.
- Produces: `create_farm(name: str, polygon: dict, reel_ha_per_day: float) -> str` writing `farms` and `plots`.
- Produces: `run_table(farm_id: str, cutoff: date, model_size: str = "5M", inputs: str = "history") -> str`: reads `forecasts.p_below_trigger` for the farm's cells, applies `farm_decision`, writes one `decisions` row per plot with `source = "table"`, returns the `run_id`.
- Produces: `hindsight_action(farm_id: str, cutoff: date) -> Literal["start", "wait"]` from realized `swi`: `start` if any plot reached 0.45 by the lead on which a delayed round would reach it.

- [ ] **Step 1:** Save one real API response as the fixture. Tests: `test_parse_parcels_area_and_id` (the parcel with `plot_id == "2023-263868"` has `area_ha == 2.02`), `test_nearest_cell_rejects_far_points` (a point in mid-Atlantic raises). Run; fail; implement; pass.
- [ ] **Step 2:** Create the demo farm from the polygon in the fixture with `reel_ha_per_day = 12`. Verify 20 plots and 141.4 ha.
- [ ] **Step 3:** Run `run_table` for cutoffs every 2 days from 2025-05-01 to 2025-06-30 and print action against `hindsight_action`. Commit.

---

## Stream D: Agents and Langfuse

### Task D1: Tracing wrapper and tools

**Files:** Create `src/farmanach/tracing.py`, `src/farmanach/agents/tools.py`, `tests/agents/test_tools.py`

**Interfaces:**
- Produces: `tracing.run_trace(name: str, **meta)` and `tracing.span(name: str, **meta)` context managers, and `tracing.score(trace_id: str, name: str, value: float, comment: str = "") -> None`. Follow the current Langfuse Python quick start for the calls underneath.
- Produces tools, each traced as a span:
  - `run_sql(query: str) -> list[dict]`: read-only; rejects anything that is not a single `SELECT` or `WITH`; appends `LIMIT 200` when there is none; records rows read and duration.
  - `get_forecast(cell_id: int, cutoff: str, model_size: str = "28M") -> dict`: quantiles by lead from `forecasts`, calling `forecast_cutoff` for that cell when missing.
  - `prob_below_tool(quantiles: list[float], threshold: float) -> float`.
  - `get_runbook() -> dict`.
  - `get_backtest(lead_day: int, model_size: str) -> dict` from `backtest_scores`.
  - `get_analogs(cell_id: int, cutoff: str) -> list[dict]` from `analog_years`.
  - `plan_round_tool(farm_id: str, cutoff: str) -> dict` wrapping `farm_decision`.
  - `file_ask(run_id: str, plot_id: str, kind: str, reason: str) -> str` and `draft_outbox(run_id: str, farm_id: str, kind: str, payload: dict) -> str`.

- [ ] **Step 1:** Tests: `test_run_sql_rejects_insert`, `test_run_sql_rejects_two_statements`, `test_run_sql_adds_limit`. Run; fail; implement; pass. Commit.

### Task D2: Roles and the orchestrator

**Files:** Create `src/farmanach/agents/schemas.py`, `src/farmanach/agents/roles.py`, `src/farmanach/agents/orchestrator.py`, `tests/agents/test_orchestrator.py`

**Interfaces:**
- Produces: `run_farm(farm_id: str, cutoff: date, mode: Literal["agents", "agents_no_critic"] = "agents", llm: LLM | None = None) -> RunResult` with `run_id`, `trace_id`, `action`, `start_date`, `ask_id`, `outbox_id`. `LLM` is a protocol with `complete(model, messages, tools, response_schema) -> dict`, so tests pass a fake.
- Produces: one `agent_outputs` row per step and `decisions` rows with `source = mode`.
- Roles and their typed outputs (pydantic, in `schemas.py`): Orchestrator → `Plan`, final `Decision`; Scout → `Evidence`; Forecaster → `ForecastNote` (trust statement from `get_backtest`); Agronomist → `Finding` (cites runbook keys); Equipment planner → `RoundPlan`; Critic → `Verdict` (`proceed` or `ask`, hinge factor, disagreement with analogs); Drafter → `OutboxDraft`.

Fixed behaviour:
- The orchestrator runs on `settings().orchestrator_model`; the others on `subagent_model`.
- A `Finding` that cites a key absent from `get_runbook()` fails grounding; the run retries that agent once, then files an ask with `kind = "review"` and reason "ungrounded finding" instead of deciding.
- Malformed JSON gets one retry, then the same escalation.
- If the final action differs from the table's action for the same farm and cutoff, the outbox payload carries both.
- A `Verdict` of `ask` ends the run with an open ask and no outbox item.

- [ ] **Step 1:** Tests with a fake `LLM`: `test_run_writes_one_output_per_step`, `test_ungrounded_finding_escalates_to_ask`, `test_malformed_json_retries_once_then_asks`, `test_no_critic_mode_skips_critic`, `test_disagreement_with_table_is_in_payload`. Run; fail; implement; pass.
- [ ] **Step 2:** Run once against Mistral on the demo farm at cutoff 2025-05-21. Verify the trace in Langfuse shows every agent step, SQL span and Timestral span, with tokens and cost. Commit.

### Task D3: Answering an ask

**Files:** Create `src/farmanach/agents/resume.py`, `tests/agents/test_resume.py`

**Interfaces:**
- Consumes: `volumetric_to_swi` (C3), `forecast_cutoff` (B1), `cells.wilting_point` and `field_capacity` (A2).
- Produces: `answer_ask(ask_id: str, value: float) -> RunResult`: marks the ask answered, converts the reading, forecasts that cell again with the reading as the cutoff day's value (`overrides`, `anchored_by = ask_id`), and re-runs `run_farm`.
- Produces: `stand_in_reading(plot_id: str, cutoff: date) -> float`: the next day's `wg_racine` for the plot's cell, for replays only.

- [ ] **Step 1:** Tests with fakes: `test_answer_marks_ask_answered`, `test_answer_writes_anchored_forecast`, `test_bad_reading_leaves_ask_open` (a reading of 25 raises and the ask stays `open`). Run; fail; implement; pass. Commit.

### Task D4: Dataset, experiments and scores

**Files:** Create `src/farmanach/evals/episodes.py`, `src/farmanach/evals/experiments.py`, `tests/evals/test_scores.py`

**Interfaces:**
- Produces: `pick_episodes(n: int = 30) -> list[Episode]` by SQL from the demo farm's region and season 2025: a third 7 to 21 days before a crossing, a third that never cross, a third where rain reversed a fall.
- Produces: `run_experiment(mode: Literal["table", "agents", "agents_no_critic"]) -> None`, logging to the Langfuse dataset `onset-episodes-v1`.
- Produces: pure scorers `table_agreement(action: str, table_action: str) -> float`, `hindsight_match(action: str, hindsight: str) -> float`, `ask_warranted(action: str, table_action: str, hindsight: str) -> float | None`, `grounding(cited: Sequence[str], runbook_keys: Sequence[str]) -> float`.

- [ ] **Step 1:** Tests: `hindsight_match("start", "start") == 1.0`; an `ask` counts as matching neither (`0.0`); `ask_warranted("ask", "wait", "start") == 1.0`, `ask_warranted("ask", "wait", "wait") == 0.0`, and `None` when the action is not `ask`; `grounding(["trigger_swi", "made_up"], ["trigger_swi"]) == 0.5`. Run; fail; implement; pass.
- [ ] **Step 2:** Run the three experiments, attaching every score to its trace, plus `coverage` (1 if the realized `swi` at lead 7 fell inside q10 to q90 for the hinge plot). Record hindsight match, ask rate, warranted-ask rate and cost per run in `docs_and_plans/guides/backtest-results.md`. Commit.

---

## Stream E: Covariates, the grower's page and the demo

### Task E1: Archived rain forecasts

**Files:** Create `src/farmanach/data/nwp.py`, `tests/data/test_nwp.py`, `tests/fixtures/open_meteo_precip.json`

**Interfaces:**
- Produces: `daily_by_lead(hourly: dict) -> list[dict]` turning one Open-Meteo response into rows of `valid_date`, `lead_day` (0 to 7), `value`: the sum over the 24 hours starting at 06 UTC on the labelled date; a day with fewer than 22 hours present gives `None`.
- Produces: `load_precipitation(cell_ids: Sequence[int], start: date, end: date) -> int` writing `nwp_previous_runs` with `variable = "precipitation"`, 20 locations per request, one second between requests, a 60-second wait and one retry on HTTP 429.

- [ ] **Step 1:** Save one real response as the fixture. Tests: `test_daily_sum_uses_06_utc_window`, `test_short_day_is_none`, `test_lead_columns_map_to_lead_day`. Run; fail; implement; pass.
- [ ] **Step 2:** Load 300 cells (the demo farm's cells first) from 15 February to 10 July for 2025, then 2026 and 2024. Each cell and season costs about 8 quota units out of 10,000 per day per IP. Commit.

### Task E2: The grower's page

**Files:** Create `app/streamlit_app.py`, `src/farmanach/app/views.py`, `tests/app/test_views.py`

**Interfaces:**
- Consumes: `decisions`, `asks`, `outbox`, `forecasts`, `plots`; `answer_ask` (D3); `run_farm` (D2); `run_table` (C4).
- Produces: `views.decision_card(run_id: str) -> dict` with, per plot, the q10/q50/q90 of `swi` by lead, the probability, the ratio, the action, the crossing range, and the Langfuse trace URL.
- Page sections: cutoff picker; the farm's plots; the decision card; an ask form that takes a reading as a fraction and shows the `ValueError` message on bad input; approve and reject buttons that set `outbox.status` and `decided_by`.

- [ ] **Step 1:** Tests on fixture rows: `test_card_lists_every_plot`, `test_card_carries_trace_url`. Run; fail; implement; pass.
- [ ] **Step 2:** Walk the loop by hand: pick 2025-05-21, run, answer the ask with a reading, approve the work order; check the three tables. Commit.

### Task E3: Demo and submission

**Files:** Create `docs_and_plans/guides/demo-script.md`; modify `README.md`

- [ ] **Step 1:** Write the three-minute script on the organizers' five steps, with the cutoff, the farm and the numbers to say, including the three misses listed in `scenario-experiments.md`.
- [ ] **Step 2:** Update `README.md`: how to run the sweep, the backtest and the page; what is real and what is synthetic; what was built today.
- [ ] **Step 3:** Record the video by 16:15 on the team lead's machine. Submit the repository, the video and the Langfuse project link before the 16:30 hard stop.

---

## Manual checks before the demo

- Run the sweep for a cutoff nobody has used, and time it.
- Open the trace of the demo run and read it top to bottom as a judge would.
- Type a wrong reading (25) into the ask form and confirm the message.
- Reject one work order and confirm nothing else changes.
