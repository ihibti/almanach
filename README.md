# Farmanach

A farm advisory desk that acts before the problem shows up, built around one decision: when to start irrigating maize. Timestral forecasts the soil water of each plot's grid cell two weeks ahead, with a range around every day. Agents led by Mistral Large 4 combine that range with the rain forecast, the crop stage, the cost of a pass and the capacity of the irrigation equipment into a start date an agronomist would sign. When the range is too wide to decide, the agent asks the grower to read the soil probes instead of guessing.

Built on 2026-12-05 at "Ahead of Time", the Mistral and ClickHouse hackathon in Paris (open track, farming).

## Why each tool

| Tool | What it does here that nothing else could |
|---|---|
| **Timestral** | The only part that looks forward. With no training on this data it turns the soil-water history of a cell into a range for each of the next 14 days; the chance of running short is read from that range. The agents also call it as a tool: three what-if forecasts around the probe's uncertainty, and one more from the grower's own reading. |
| **ClickHouse** | The memory and the referee. 205.7 million rows of soil history since 1970 and 13.0 million forecasts; a whole season over France is scored against what happened in 5 seconds of SQL; the similar years are one query. The page, the agents and the backtest read the same tables, and every decision, question and work order is a row. |
| **Mistral agents** | Five narrow roles, each checked by code: the agronomist must cite the sourced runbook or its answer is rejected, the planner must name the plot the round really ends on, the orchestrator can only choose an action the rule allows. Small models do the narrow jobs; Mistral Large 4 makes the one judgment call, act now or ask the grower. |
| **Langfuse** | How we know. Every run is one trace with each tool call, each agent, tokens and cost, and six scores, one of them hindsight. The 38 replay dates are a dataset with a scored experiment. |

## Status

Everything in this repository was written during the event. What runs today:

- **Data:** the SIM2 soil water grid of Météo-France in ClickHouse: 9,892 cells, daily, **1970 to yesterday, 57 years and 205.7 million rows**, loaded server-side from Météo-France in under 3 minutes. Soil constants per cell, the 10 most similar past years per cell and date (`analog_years`), and archived ECMWF rain forecasts by lead time for 201 cells. Example: `sql/031_years_crossing_since_1970.sql` reads the demo farm's 57 years in 0.03 s (21 % of years crossed the trigger within 14 days of 18 June).
- **Forecast:** Timestral forecasts the soil wetness index 14 days ahead for every cell: **13.0 million stored forecasts**. Three seasons are scored against persistence over all of France, each in 5 to 6 seconds of SQL: 2024, 2025 and held-out 2026 (`docs_and_plans/guides/backtest-results.md`). Any other window runs with one command (see "Holdout at judging time").
- **Decision:** a cost-loss rule over the reel's round gives start, wait or ask; agents on Mistral (Large 4 for the final call) check it, ask the grower for a probe reading when a reading would change the action, and draft the work order (`docs_and_plans/guides/agent-desk.md`).
- **Trace:** every agent run is a Langfuse trace with scores; every forecast, decision, ask and work order is a row in ClickHouse.
- **Page:** a React page for the grower under `front/`, with a national map of the cells at risk within 7 days.

## What is not finished

- **Rain is not an input of the forecast.** Timestral sees the soil-water history only; the agents read the rain forecast as evidence. Feeding it to the model cut the error at 7 days by 19 % on 60 cells but made the range too narrow (coverage 0.83 to 0.63), so it stayed out.
- **The reel is made up.** The parcels and the soil are real; the equipment (one reel, 12 hectares a day) is a synthetic operations log.
- **One farm, one crop, one decision.** The trigger is fixed for maize and does not follow the growth stage.
- **The probe reading is typed by hand.** No sensor feeds the tool.
- **Soil constants are per 8 km cell,** not per plot.
- **The agents were compared with the plain rule on 38 dates of one season on one farm.** That is too small to say they are better.
- **Two weeks ahead is weak in some years:** the decision value falls to 0.15 at 14 days in held-out 2026, and in wet 2024 persistence beats Timestral at 7 days in two regions.
- **Timestral sees 2 of the 57 years.** Each forecast reads the 730 previous days; the model takes up to 32,768 steps. A longer history is untested.
- **Two model sizes are mixed.** The national scores the agents read come from 5M; the demo farm is forecast with 28M, which leaves fewer cases undecided (33 % against 43 % in the 2026 spike). Sizes above 28M bring nothing on this target.
- **The chance of crossing within the round is a lower bound.** Timestral gives a range per day, not paths, so the code takes the highest daily chance over the window; rain mid-window makes it too low.
- **The probe reading replaces only the last day of the history.** Nobody has checked yet that the forecast moves by the size of the reading. The decision rests on the 15 % to 20 % quantiles (cost-loss ratio 0.16), and only the 10 % to 90 % range is scored.
- **Nothing leaves the building.** An approved work order is a row in ClickHouse; nothing is sent to a phone, no run is scheduled each morning, and water restrictions or pumping quotas are not read.

## What comes next

The same loop (forecast with a range, a sourced rule, agents that ask when a fact would change the answer, everything stored and scored) takes more inputs and more decisions. In order of how close each one is:

| Next step | Data | What it changes | Where we stand |
|---|---|---|---|
| **Rain forecast inside the model** | ECMWF forecasts, already archived in ClickHouse for 201 cells | A sharper forecast at 7 to 14 days, where we are weakest | Measured today: error 0.043 to 0.035 at 7 days; the range must be recalibrated from the stored backtest before it is trusted |
| **Connected probes** | Tensiometers and capacitive probes on the plots | A reading every morning instead of a question to the grower; the forecast restarts from the measured soil | The mechanism is built and used in the demo with a typed reading |
| **Tractor and reel telemetry** | ISOBUS, J1939 and GNSS logs from the machines | The round stops being an assumption: real hectares per day, where the reel is, breakdowns. Across a machinery cooperative (10,374 in France), one plan for equipment shared by several farms | No open dataset is large enough (the biggest we found: 5 tractors, 1,245 hours), so this needs a partner cooperative |
| **Nitrogen and soil minerals** | Drainage and runoff, which sit in the same 205.7 million row SIM2 table; soil analyses (GIS Sol BDAT, RMQS, LUCAS topsoil) | A second decision: do not spread nitrogen just before the soil drains and washes it out. Soil analyses also give each plot its own water capacity instead of one value per 8 km cell | Not started; the drainage series is loaded and can be forecast and scored with the code that scores soil water |
| **Other crops and growth stages** | Temperature from SIM2 for degree-days; one sourced runbook per crop | The trigger follows the stage of the crop; the same desk for wheat, sunflower, vines | The thresholds live in one sourced file, so a second crop is a second file; choosing the file per plot is not wired |
| **The whole basin, for water managers** | The national sweep: 9,892 cells, every second day; drought decrees (VigiEau) | Next week's irrigation demand by basin, and restrictions as a constraint on each farm's plan | The map is on the page. Already readable from the stored forecasts for 2025, cells above the threshold within a week: 1 May 2,215, 15 May 3,983, 31 May 6,046, 10 June 6,470, 18 June 7,904, 30 June 9,578 (of 9,892). |

## Run it

Secrets go in `.env` at the repository root (see `.env.example`).

```
uv sync
uv run pytest -q
uv run farmanach init-db
uv run farmanach seed
uv run farmanach desk --farm demo-mont-de-marsan --cutoff 2025-06-18
uv run uvicorn farmanach.api:app --port 8000
```

The page: `cd front`, then `npm install` and `npm run dev`.

## Holdout at judging time

Give it any window of cutoffs: it forecasts every SIM2 cell on each cutoff (one every second day), scores the forecasts against what SIM2 recorded and against persistence, and writes the tables to `experiments/holdout-<first>-<last>.md`. A free window never overwrites the season scores in `backtest_scores`.

```
TIMESTRAL_DEVICE=cuda uv run farmanach backtest --first 2023-07-01 --last 2023-07-31 --resume
```

- About 10 s per cutoff on a laptop GPU (RTX 3050, 9,892 cells, Timestral 5M), against about 70 s on a laptop CPU; leave `TIMESTRAL_DEVICE` unset for the CPU. Scoring takes about 1 s.
- `--resume` skips cutoffs that already hold a national forecast, so a run cut short can simply be started again. `--score-only` rescores what is stored.
- Any window from 1972 on works: `sim2_daily` holds 1970 to yesterday and each forecast reads the 730 previous days.

## Where things are

| Path | What |
|---|---|
| `docs_and_plans/guides/event-brief.md` | Rules, scoring and stack of the hackathon |
| `docs_and_plans/guides/data-sources.md` | Every data source we checked today, with working URLs and gotchas |
| `docs_and_plans/guides/agronomic-runbook.md` | Sourced thresholds that map a forecast to an action |
| `docs_and_plans/guides/scenario-experiments.md` | The measurements that chose the scenario: three candidates on 300 cells |
| `docs_and_plans/work/doing/2026-12-05-farmanach-design.md` | The design, the storage contract and the five workstreams |
| `docs_and_plans/work/doing/2026-12-05-farmanach-plan.md` | The implementation plan and who owns what |
| `docs_and_plans/guides/backtest-results.md` | Forecast and decision scores, per lead and per region |
| `docs_and_plans/guides/agent-desk.md` | How the agents decide, what is enforced in code, what is stored |
| `seed/` | The demo farm: 20 real maize parcels near Mont-de-Marsan with forecasts and table decisions |

## Local setup

Model weights and the Timestral inference code are not committed.

```
git clone https://github.com/mistralai/timestral vendor/timestral
```

Weights come from `huggingface.co/mistralai/Timestral-{5M,28M,123M,209M}`; put each under `models/Timestral-<size>/`. `TimestralForecaster.from_pretrained` accepts that local path.

Secrets (Mistral, ClickHouse, Langfuse) go in `.env`, which is ignored by git.
