# Farmanach: design

Status: scenario, operator and data rules approved by the team lead at 12:25 on 2026-12-05. Stream owners are still to be assigned. Submission is at 16:00.

Companion guides in `docs_and_plans/guides/`: `event-brief.md` (rules and scoring), `data-sources.md`, `agronomic-runbook.md` (sourced thresholds), `scenario-experiments.md` (the measurements behind this choice).

## Intent

One decision, done properly: **when to start irrigating maize.**

Every spring a maize grower has to decide when to launch the first irrigation round. Too early wastes water and money; too late costs yield in the weeks around flowering. Farmanach is that grower's assistant. It forecasts each plot's root-zone water two weeks ahead with Timestral, and agents led by Mistral Large 4 turn that range, the rain forecast, the crop stage, the cost of a pass and the capacity of the equipment into a start date. When the range does not settle it, the agent asks the grower to read the soil probes instead of guessing.

## Why this scenario

Three candidates were measured on the same 300 cells (`scenario-experiments.md`).

- **Maize irrigation onset** is the only one where Timestral does the forecasting work: 27 to 39% better than persistence at 7 and 14 days with history alone, and a decision value of 0.82 (2025) and 0.59 (2026) on a scale where 1 is perfect foresight.
- **Vine frost** is weather forecasting: Timestral with the ECMWF forecast as a covariate loses on error to a 30-day bias correction of that same forecast, with 43 events to judge on.
- **Field-work windows** follow rain, not the soil index (checked against real sowing progress), and Timestral has no skill on rain-based workable days beyond one day.

## Who decided what

**Decided by the team lead**
- The name: Farmanach.
- Farming, open track, France; one aspect, nailed, as the organizer advised.
- The scenario: maize irrigation onset.
- The user: a grower, on their own farm.
- Data has to be real. Equipment may be synthetic for now.
- Timestral forecasts; Mistral Large 4 prescribes; the agent can ask the grower to measure soil humidity.
- A decision rests on several factors, never on one report.
- Ambitious use of Mistral Large 4, and strong observability.
- Public repository, team of five.

**Proposed here, open to correction**
- Plots are real maize parcels from the public parcel register (RPG); the grower picks theirs.
- Equipment enters as a synthetic irrigation log: each farm's reel covers a fixed area per day, so a full round takes several days and must start before the last plot reaches the trigger.
- A decision table in code is the scored baseline; the agents make the final call and are scored against it.

## Goals

- One command takes a cutoff date and returns forecasts, decisions and scores for every cell.
- Forecasts for all SIM2 cells in ClickHouse, with cutoff, creation time, model size and inputs.
- A backtest over three seasons against persistence and an analog-year baseline, computed in SQL.
- A decision score: Brier skill and economic value of "the plot reaches the trigger within 7 and 14 days".
- An agent run traced end to end in Langfuse, with cost and at least three scores.
- A working ask: request, reading, new forecast, decision.

## Non-goals

- Frost, field access, sowing, harvest and cattle. They stay in the runbook for later.
- Daily scheduling of plots already under irrigation.
- Real equipment data: the equipment log is synthetic and labelled. Nothing else is synthetic.
- A polished interface.

## Anti-goals

- A number in a prescription that does not come from Timestral.
- A backtest fed with the rain that actually fell.
- A threshold or cost the runbook does not contain.
- An agent run with no trace.
- A demo that works on one hand-picked plot.

## Constraints

- About three and a half hours and five people.
- The event's hard rules (see the brief).
- Irrigation onset happens in May and June, so the demo replays a past cutoff; any cutoff must run on demand for the judging-time holdout.
- SIM2 is model analysis on an 8 km grid over roughly the top 2 m, not a probe in a field.
- Open-Meteo quota: about 8 units per cell and season, 10,000 per day per IP; the venue Wi-Fi is one IP.

## The decision

For each irrigated maize plot and each cutoff date, one of three outputs:

| Output | When |
|---|---|
| **Start the round on day N** | The probability of reaching the trigger within the round's duration exceeds the cost-loss ratio |
| **Wait, review on day N** | The probability is clearly below the ratio |
| **Ask for a reading** | The probability is within 0.15 of the ratio, or the factors disagree |

**Factors**

| Factor | Source | Role |
|---|---|---|
| Root-zone water, 14 days ahead | Timestral on `SWI`, 21 quantiles | Probability of reaching the trigger (`SWI` ≤ 0.45, from FAO-56 p = 0.55) by each day |
| Rain forecast | ECMWF forecast as a known covariate (tier 1) | Already inside the water forecast; reported next to it |
| Crop stage | Céré'Obs maize, by region | Irrigation matters most from 15 leaves to 10–15 days after female flowering |
| Cost and loss | Runbook | A 30 mm pass costs about 40 €/ha and protects about 250 €/ha: ratio 0.16 |
| Equipment round | Synthetic farm log | A round of D days must start D days before the last plot reaches the trigger |
| Water restriction orders (stretch) | To be sourced | Never prescribe irrigation that is restricted; escalate instead |

The probability of crossing a threshold is read from the 21 quantiles by linear interpolation, in code. No agent computes a probability.

## Data and tiers

| Tier | Cells | Inputs | Model | Purpose |
|---|---|---|---|---|
| 0, scale | all 9,892 | SIM2 history | 5M (450 series/s: 22 s per cutoff) | The national sweep and the bulk backtest |
| 1, covariates | 300 to 1,000 | history plus the archived rain forecast | 28M | The leakage-free covariate backtest |
| 2, deep dive | plots flagged by triage | everything, plus analog years and crop stage | 28M | The agent runs |

- **SIM2 loads server-side** from the Météo-France URLs into ClickHouse: 1958 to 2026, about 250 million rows.
- **Analog years.** For a plot and a date, SQL finds the past years whose water level and trend were closest and reports when they reached the trigger. This is both the baseline to beat and a second opinion for the critic.
- **Rain covariate.** Feed forecast values over the past as well as ahead, or widen the range from stored coverage: mixing observed past rain with forecast future rain cut the error by 19% but dropped coverage from 0.83 to 0.63.
- **Plots are real.** The IGN parcel API returns the declared maize parcels inside a polygon, with their area and crop code, in under a second and without a key (20 parcels and 141 ha around Mont-de-Marsan for 2023). The grower marks which ones are theirs; each parcel maps to its SIM2 cell.
- **Equipment is synthetic** and labelled: the farm declares a reel and the area it covers per day.
- **The grower's reading in replays** is the next day's real analysis value, used as a stand-in, because no measured soil moisture is open for France.

## Agents

Mistral Large 4 orchestrates. Sub-agents may run on smaller Mistral models. Every agent returns a typed object that is stored in ClickHouse and traced in Langfuse.

| Agent | Does | Hands off |
|---|---|---|
| Orchestrator (Large 4) | Reads the trigger (daily triage, a grower's question, a reading that arrived); plans; assigns steps; makes the final call | plan, decision |
| Scout | Writes and runs read-only SQL: the plot's history, its neighbours, its analog years, the regional crop stage | evidence |
| Forecaster | Chooses horizon, inputs and model size; calls Timestral; reads the stored backtest for that region and lead and says how far to trust the range | forecast reference, trust note |
| Agronomist | Applies the runbook through the probability tool: trigger, critical window, cost-loss | finding |
| Equipment planner | Orders the farm's plots by expected crossing date and fits the round to the reel's capacity | round plan |
| Critic | Checks every cited threshold against the runbook; compares Timestral's range with the analog years; names the factor the decision hinges on; chooses between asking and proceeding | verdict or ask |
| Drafter | Writes the week's plan and the work order for the reel, with the range and the cost-loss ratio | outbox item, pending |

**Stops that cannot be skipped**
- Every outbox item waits for the grower's approval.
- An ask halts the run until a reading arrives or the ask expires.
- When the agents' decision differs from the table's, the run escalates with both shown.

**Asking the grower**
- **Probe reading.** The grower reports a volumetric reading. It is converted to `SWI` with that cell's wilting point and field capacity, fitted in SQL from `SWI` against `WG_RACINE` (median R² 0.995). It is appended as the newest observation, Timestral forecasts again, and the new forecast references the reading.
- **Stage check.** When the regional stage sits near the edge of the critical window, the agent asks how many leaves the crop has.
- **In the demo** a person types the answer. **In replays** the reading is the next day's analysis value, which the forecast had not seen, labelled as a stand-in.
- **Expected rate:** 21 to 33% of onset cases at a 7-day lead fall in the undecided band.

**Framework.** Plain Mistral SDK with a small loop of our own, so each step is easy to trace. Model ids come from the Mistral docs.

## Storage contract

These tables are the interface between workstreams. Agree on them first.

| Table | Key columns | Written by |
|---|---|---|
| `sim2_daily` | `cell_id`, `date`, 26 variables | A |
| `cells` | `cell_id`, `lambx`, `lamby`, `lat`, `lon`, `region`, `wilting_point`, `field_capacity` | A |
| `cereobs_weekly` | `crop`, `region`, `week`, stage percentages | A |
| `analog_years` | `cell_id`, `cutoff`, `analog_year`, `distance`, `days_to_trigger` | A |
| `nwp_previous_runs` | `cell_id`, `valid_date`, `variable`, `lead_day`, `value` | E |
| `farms`, `plots` | `farm_id`, `reel_ha_per_day`, `equipment_synthetic`; `plot_id` (RPG parcel id), `farm_id`, `cell_id`, `area_ha`, `crop_code`, `rpg_year` | C |
| `forecasts` | `run_id`, `cell_id`, `variable`, `cutoff`, `target_date`, `lead_day`, `model_size`, `inputs`, `anchored_by`, `made_at`, `quantiles` (21 values) | B |
| `backtest_scores` | `season`, `lead_day`, `model_size`, `inputs`, error, quantile loss, coverage, Brier skill, value | B |
| `decisions` | `run_id`, `plot_id`, `cutoff`, `action`, `start_date`, `probability`, `cost_loss_ratio`, `hinge_factor`, `inputs`, `source` (table or agent), `trace_id` | C, D |
| `agent_outputs` | `trace_id`, `run_id`, `agent`, `step`, `output`, `model`, `tokens`, `cost`, `latency_ms`, `at` | D |
| `asks` | `ask_id`, `plot_id`, `kind`, `reason`, `status`, `asked_at`, `value`, `answered_at` | D, E |
| `outbox` | `item_id`, `plot_id`, `kind`, `payload`, `status`, `decided_by`, `decided_at`, `trace_id` | D, E |

## Observability and evaluation

- **One Langfuse trace per run,** with a span per agent step, per SQL query (rows read, duration) and per Timestral call (model size, series count, duration).
- **Trace ids are stored in ClickHouse** next to every decision and outbox item.
- **Scores on each trace:**
  - coverage: the truth landed inside q10 to q90;
  - hindsight: the action matches the one the realized values would choose;
  - table agreement;
  - grounding: every cited threshold exists in the runbook;
  - ask warranted: the action from the forecast differed from the action in hindsight;
  - cost per run.
- **A Langfuse dataset of onset episodes** picked by SQL: plots one to three weeks before crossing, plots that never cross, and plots where rain reversed the trend.
- **Three experiments over it:** table only, agents, agents without the critic.

## Backtest and holdout

- **Seasons:** 2024 and 2025 for development, 2026 held out. The spike looked at 2026 once on 300 cells and tuned nothing.
- **Rolling origin:** cutoffs every 2 days from 1 May to 30 June, every cell, 14 lead days.
- **Baselines:** persistence, and the analog-year median.
- **Measures, in SQL:** absolute error, quantile loss and q10 to q90 coverage by lead, model size and inputs; Brier skill and economic value of "reaches the trigger within 7 and 14 days"; error on the crossing date.
- **Holdout at judging:** the same command with a cutoff the judges pick.
- **Misses:** the report includes the worst regions and leads, the 2026 drop in skill, and the coverage loss with mixed rain inputs.

## Demo, following the organizers' five steps

1. A trigger: on a replayed date in late May, a grower opens Farmanach on their real maize parcels; the national sweep shows where they stand among every cell in France.
2. The orchestrator's plan for that farm and which agent takes each step.
3. The SQL (analog years) and the Timestral call behind the numbers.
4. The decision card: start date with its range, probability against the 0.16 ratio, the round plan, and an ask. A reading arrives and the decision resolves.
5. The Langfuse trace for that run with latency and cost, then the backtest table.

## Workstreams

| Stream | Scope | First deliverable |
|---|---|---|
| A. Data | ClickHouse service; SIM2 and grid load; regions; Céré'Obs maize; wilting point and field capacity per cell; analog-year SQL | `sim2_daily` for 2023 to 2026 within 30 minutes, then the full history |
| B. Forecast and backtest | Timestral service (5M sweep, 28M deep dive); `forecasts`; backtest SQL; covariate variants; range widening | One cutoff over all cells stored and scored |
| C. Decision core | Runbook as data; probability from quantiles; cost-loss; crossing date; round planner; real parcels from the RPG; synthetic equipment; decision backtest | Tested pure functions, then `decisions` for one cutoff |
| D. Agents and Langfuse | Orchestrator, sub-agents, tools; traces, scores, dataset, experiments; cost per run | One traced run on one farm |
| E. Covariates, loop and demo | Open-Meteo pulls for tier 1; approval and ask page; the week's plan; video; submission | `nwp_previous_runs` for 300 cells, then the approval page |

## Testing

- The decision core is pure functions with unit tests from the first commit: probability from quantiles, cost-loss, crossing date, round planner, probe conversion.
- Loaders and SQL builders are tested on small fixture files.
- The agents are tested through the Langfuse dataset.

## Open questions

**For the mentors**
1. Does the shared cluster expose Timestral as a SQL function?
2. How is the judging-time holdout applied to an open-track project with its own data?
3. Is submission at 16:00 or 17:00?

**For us**
4. Our own ClickHouse Cloud service, or a writable schema on the shared cluster?
5. A sourced figure for when maize irrigation may start (leaf stage) and for a reel's daily capacity.
6. An open source for water restriction orders.

## Left to the builder

- Context length, batch size and the exact cutoffs.
- Which smaller Mistral models run the sub-agents.
- The technology of the approval page.
- Which commune the demo farm sits in, and the page size of the parcel API.
- The distance measure for analog years.
