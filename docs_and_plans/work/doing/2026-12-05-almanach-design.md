# Almanach: design

Status: draft, waiting for approval. Written 2026-12-05 at 11:45; submission is at 16:00.

Read `docs_and_plans/guides/event-brief.md` for the rules and scoring, `data-sources.md` for the data, and `agronomic-runbook.md` for the thresholds.

## Intent

A farm advisory desk for the open track. Timestral forecasts the state of each plot with a range around every day. Agents led by Mistral Large 4 turn several of those ranges, together with crop stage and cost, into one prescription per plot. When the ranges do not settle the decision, the agent asks the grower for a measurement instead of guessing.

The reason for building it this way is the rubric: evidence beats polish, the prescription must be one an expert would sign, and agents must stop and ask before anything risky.

## Who decided what

**Decided by the team lead**
- Farming, open track, France.
- Timestral forecasts weather, ground and plant series; Mistral Large 4 prescribes.
- The agent can ask the grower to measure soil humidity.
- Soil water and frost are coupled: a decision rests on several factors, never on one report.
- Ambitious use of Mistral Large 4, and strong observability.
- Public repository, team of five.

**Proposed here, open to correction**
- The operator is a cooperative agronomist covering thousands of plots; growers receive the bulletins and the measurement requests.
- Three rule sets in the first build (irrigation, frost protection, field access); sowing and cattle heat stress are stretch goals.
- A decision table in plain code is the scored baseline; the agents make the final call and are scored against it.
- Everything under "Design" below.

## Goals

- One command takes a cutoff date and produces forecasts, decisions and backtest scores for every cell.
- Forecasts for all 9,892 SIM2 cells stored in ClickHouse with cutoff, creation time and model size.
- A backtest by lead day against two baselines, computed in SQL.
- A decision-level score: the action chosen from the forecast against the action hindsight would choose.
- An agent run that is fully traced in Langfuse, with its cost and at least three scores.
- A working stop-and-ask loop: measurement request, reading, re-anchored forecast, decision.

## Non-goals

- Forecasting the weather better than a national weather service.
- Real parcels: the plot registry is synthetic.
- Sending anything to a real grower.
- A polished interface.

## Anti-goals

- A prescription whose numbers do not come from Timestral.
- A backtest that feeds the model the weather that actually happened.
- A threshold or cost the runbook does not contain.
- An agent run with no trace.
- A demo that only works on one hand-picked plot.

## Constraints

- About four hours of build time and five people.
- Hard rules of the event: Timestral forecasts, everything in ClickHouse, everything in Langfuse, one backtest, nothing reaches the real world unapproved, say what is new.
- A holdout is scored at judging time. How that works for our own data is unknown, so any cutoff date must run on demand.
- Open-Meteo quota: about 65 locations per day per IP at 20 columns, and the venue Wi-Fi is one IP.
- SIM2 is model analysis on an 8 km grid, not a probe in a field.

## Approaches

**Where to build it**

| Option | For | Against |
|---|---|---|
| France, SIM2 (chosen) | 9,892 cells; soil water, min temperature, rain and evapotranspiration in one file; Céré'Obs crop stages; local story | Model analysis, not probes; no soil temperature |
| United States, USCRN | Measured soil moisture and soil temperature at five depths, hourly | About 1,000 series; stale crop-stage data |
| Both | Measured check on forecast skill | A second loader with four hours on the clock |

The team lead chose France.

**How several factors become one decision**

| Option | For | Against |
|---|---|---|
| Decision table only, agents explain | Replayable over every cell and date; cheap | Wastes Mistral Large 4; weak multi-agent score |
| Agents decide freely from specialist reports | Most agentic | Cannot be replayed at scale; no baseline to judge it against |
| Table as scored baseline, agents decide and may dissent (chosen) | Both are measurable: the table over every cell, the agents over a set of episodes, and the comparison is the headline evaluation | Two code paths to build |

The team lead asked for multifactor decisions and ambitious use of Mistral Large 4. The third option is the proposal that delivers both.

## Design

### Operator and loop

1. **Sweep.** Every day, forecast every cell and run the decision table over every plot, in bulk.
2. **Triage.** SQL ranks the plots: actions due, and plots where the decision is ambiguous.
3. **Investigate.** For the flagged plots, the agents investigate and decide.
4. **Ask.** If the decision hinges on a factor the grower can measure, the agent files a measurement request and stops.
5. **Draft.** Otherwise it drafts a bulletin and a work order into an outbox.
6. **Approve.** The agronomist approves or rejects. Nothing leaves the outbox without that.

### Data and tiers

| Tier | Plots | Inputs | Purpose |
|---|---|---|---|
| 0, scale | all 9,892 cells | SIM2 history only | Plenty of series; the bulk backtest |
| 1, covariates | 60 to 300 cells | SIM2 history plus the archived weather forecast as a known covariate | The leakage-free backtest; measures what the covariate adds |
| 2, deep dive | plots flagged by triage | everything, plus analog years and crop stage | The agent runs |

- **SIM2 loads server-side** from the Météo-France URLs into ClickHouse, so the files never cross the venue Wi-Fi.
- **Archived forecasts** come from Open-Meteo Previous Runs. For target day d+k, the covariate is the `_previous_day{k}` value, so tier 1 has a 7-day horizon.
- **Plot registry** is synthetic: each plot is a SIM2 cell with a crop profile, a soil texture and a stage source. It is labelled synthetic everywhere it appears.
- **Crop stage** for maize comes from Céré'Obs by region; for vineyards it is declared on the plot.

### Forecasting

- **Targets per cell, forecast jointly:** `SWI`, `TINF_H`, `T`, `ETP`, `PRELIQ`.
- **Horizon:** 14 days on tier 0, 7 days on tier 1.
- **Model size:** a small size for the sweep and the 209M for deep dives. The backtest reports skill by size.
- **Output stored:** all 21 quantiles per cell, variable and target day.
- **Probability of crossing a threshold** is read from the 21 quantiles by linear interpolation, in code. No agent computes a probability.
- **Where it runs:** a Python service reads history with SQL, calls Timestral in batches and inserts the forecasts, unless a mentor confirms a Timestral SQL function on the cluster.

### Decisions

The runbook is data. Each rule names its factors, its thresholds, its action and its source.

| Rule set | Factors | Threshold source | Action |
|---|---|---|---|
| Irrigation (maize, potato) | forecast `SWI`; rain already inside the forecast on tier 1; crop stage; cost of a pass | FAO-56: irrigate when available water falls to 1 − p, read as `SWI` ≤ 1 − p | irrigate N mm, or hold |
| Frost protection (vineyard) | forecast `TINF_H`; declared stage; soil wetness; cost of candles against expected loss | FAO 10% and 90% kill temperatures by stage | protect, stand by, or nothing |
| Field access | forecast `SWI` against the texture threshold; rain | trafficability as % of field capacity | go, or stay off until day N |
| Sowing window (stretch) | soil temperature from stations; field access; frost after emergence | maize at ≥ 10 °C | sow in window, or wait |
| Cattle heat stress (stretch) | index from forecast temperature and humidity | dairy and beef bands | shade, water, handling time |

- **Cost-loss.** A rule recommends acting when the probability of the bad event exceeds cost divided by loss. Both numbers and the ratio are printed next to the action.
- **Pivotal factor.** This is the factor whose range straddles its threshold. If none does, the decision is settled.
- **`SWI` reading [derived].** `SWI` is taken as (water − wilting point) / (field capacity − wilting point), which makes `SWI` ≤ 1 − p the FAO-56 trigger. Confirm against the SIM2 documentation before relying on it.

### Agents

Mistral Large 4 orchestrates. Sub-agents may run on smaller Mistral models. Every agent returns a typed object that is stored and traced.

| Agent | Does | Hands off |
|---|---|---|
| Orchestrator (Large 4) | Reads the trigger (triage result, grower question, injected incident, measurement arrival); writes the plan; assigns steps; makes the final call | plan, final decision |
| Scout | Writes and runs read-only SQL: history, neighbours, analog years from 1958 on, crop stage | evidence tables |
| Forecaster | Chooses targets, horizon, covariates and model size; calls Timestral; reads the stored backtest error for that cell and lead and states how far to trust the range | forecast reference, trust note |
| Agronomists (one per rule set) | Apply the runbook to the ranges through the probability tool; cite the rule and source | findings |
| Critic | Checks every cited threshold against the runbook; looks for conflicts between prescriptions on one plot; names the pivotal factor; decides between asking and proceeding | verdict, or a measurement request |
| Drafter | Writes the bulletin and the work order, range and cost-loss ratio included | outbox item, pending |

**Stops that cannot be skipped**
- Every outbox item waits for the agronomist.
- A measurement request halts the run until a reading arrives or the request expires.
- When the agents' decision differs from the table's, the run escalates with both shown.

**Measurement loop.** A reading for a plot re-anchors the forecast to the measured level (the offset between reading and analysis, applied to the quantiles) and is stored as a new forecast that references the measurement. The first build supports soil water readings.

**Framework.** Plain Mistral SDK with a small loop of our own, so every step is easy to trace. The model ids come from the Mistral docs.

### Storage contract

These tables are the interface between workstreams. Agree on them first.

| Table | Key columns | Written by |
|---|---|---|
| `sim2_daily` | `cell_id`, `date`, 26 variables | data |
| `cells` | `cell_id`, `lambx`, `lamby`, `lat`, `lon`, `region` | data |
| `cereobs_weekly` | `crop`, `region`, `week`, stage and condition percentages | data |
| `nwp_previous_runs` | `cell_id`, `valid_date`, `variable`, `lead_day`, `value` | covariates |
| `plots` | `plot_id`, `cell_id`, `crop_profile`, `soil_texture`, `declared_stage`, `synthetic` | decisions |
| `forecasts` | `run_id`, `cell_id`, `variable`, `cutoff`, `target_date`, `lead_day`, `model_size`, `covariate_set`, `anchored_by`, `made_at`, `quantiles` (21 values) | forecast |
| `climatology` | `cell_id`, `variable`, `day_of_year`, mean and quantiles | data |
| `backtest_scores` | `variable`, `lead_day`, `model_size`, `covariate_set`, `cutoff`, error measures | forecast |
| `decisions` | `run_id`, `plot_id`, `rule_set`, `cutoff`, `action`, `probability`, `cost_loss_ratio`, `pivotal_factor`, `inputs`, `source` (table or agent), `trace_id` | decisions, agents |
| `agent_outputs` | `trace_id`, `run_id`, `agent`, `step`, `output`, `model`, `tokens`, `cost`, `latency_ms`, `at` | agents |
| `measurement_requests` | `request_id`, `plot_id`, `variable`, `reason`, `status`, `asked_at`, `value`, `answered_at` | agents, interface |
| `outbox` | `item_id`, `plot_id`, `kind`, `payload`, `status`, `decided_by`, `decided_at`, `trace_id` | agents, interface |

### Observability and evaluation

- **One Langfuse trace per run,** with a span per agent step, per SQL query (rows read, duration) and per Timestral call (model size, series count, duration).
- **Trace ids are stored in ClickHouse** next to every decision and outbox item.
- **Scores attached to traces:**
  - coverage: did the truth land inside q10 to q90;
  - hindsight: does the action match the one the realized values would choose;
  - table agreement: did the agents agree with the table;
  - grounding: does every cited threshold exist in the runbook;
  - cost per run.
- **A Langfuse dataset of historical episodes,** picked by SQL: frost nights in April, dry spells in summer, and quiet dates as controls.
- **Three experiments over that dataset:** table only, agents, agents without the critic. The comparison says whether the agents beat the table and whether the critic earns its cost.

### Backtest and holdout

- **Rolling origin:** a set of cutoff dates from 2024 to 2026, every cell, every lead day.
- **Baselines:** persistence, and day-of-year climatology computed in SQL from the full history.
- **Measures:** scaled absolute error, quantile loss, and q10 to q90 coverage, by variable, lead day, model size and covariate set, all computed in SQL.
- **Decision backtest:** the table's action from the forecast against its action from realized values, as a confusion matrix and as cost-weighted regret.
- **Holdout:** the same command with a later cutoff. SIM2 is current to yesterday, so the most recent days are a natural unseen window.
- **Misses:** a table of the worst cells and leads is part of the report.

### Demo, following the organizers' five steps

1. A trigger: today's sweep flags plots, or the organizers inject one.
2. The orchestrator's plan and which agent takes each step.
3. The SQL and the Timestral call behind the numbers.
4. The decision card: each factor with its range, threshold and probability, the action, the cost-loss ratio, and the measurement request when it fires. Then a reading arrives and the decision resolves.
5. The Langfuse trace for that run, with latency and cost, and the backtest table.

## Workstreams

| Stream | Scope | First deliverable |
|---|---|---|
| A. Data | ClickHouse service; SIM2 and grid load; Céré'Obs; climatology | `sim2_daily` for 2024 to 2026, then the full history |
| B. Forecast | Timestral service; batching; `forecasts`; backtest SQL; throughput numbers | 100 cells forecast and scored end to end |
| C. Decisions | Runbook as data; probability from quantiles; decision table; synthetic plots; decision backtest | Tested pure functions, then `decisions` over all plots |
| D. Agents | Orchestrator, sub-agents and tools; Langfuse traces, scores and experiments | One traced run on one plot |
| E. Covariates and loop | Open-Meteo pull for tier 1; outbox and measurement interface; demo video | `nwp_previous_runs` for 60 cells, then the approval page |

## Testing

- The decision core is pure functions with unit tests from the first commit: probability from quantiles, each rule, cost-loss, pivotal factor, the heat index.
- Loaders and SQL builders are tested on small fixture files.
- The agents are tested through the Langfuse dataset, not through unit tests.

## Open questions

**For the mentors**
1. Does the shared cluster expose Timestral as a SQL function?
2. How is the judging-time holdout applied to an open-track project with its own data?
3. Which submission time is authoritative, 16:00 or 17:00?

**For us**
4. Our own ClickHouse Cloud service, or a writable schema on the shared cluster?
5. Timestral throughput on our machines: series per second by model size. It sets the context length and the number of cutoffs.

## Left to the builder

- Context length per size, batch size, and the exact cutoff dates.
- Which smaller Mistral models run the sub-agents.
- The interface technology for the approval page.
- The regional mapping from cells to Céré'Obs regions.
- The layout of the synthetic plot registry.
