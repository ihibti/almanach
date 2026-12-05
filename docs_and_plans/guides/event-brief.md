# Ahead of Time: event brief

Sources: the organizers' resource pack (5 pages) and kickoff slides (35 pages), both received 2026-12-05.
Everything below comes from those two documents, except items marked **[derived]**, which are our own reading of the rules, and the Timestral section, which comes from the model card and the public repo.
Wi-Fi credentials are left out on purpose.

---

## 1. The brief in six lines

- **Event:** "Ahead of Time", a hackathon run by Mistral and ClickHouse (Langfuse is part of ClickHouse). Saturday 2026-12-05, Albert School, 18 Rue de Paradis, Paris. In person only, teams of 4 to 5.
- **Theme:** "agents that act before the problem shows up."
- **The one rule:** forecast what's coming with **Timestral**, then prescribe what to do about it with **Mistral Large 4**.
- **The output they want is a prescription, not a number.**
  - Forecast: "4,200 units, q90 of 4,800."
  - Prescription: "Order 4,800 for the stores near the stadium because there's a game on Saturday, and 4,200 everywhere else."
  - "That second sentence is what we want your agents to write."
- **Judging philosophy:** "Evidence beats polish. A plain UI with a measured backtest beats a slick demo with no numbers, every time."
- **Submit:** the repo, a short demo video, and a link to the team's Langfuse project. Hard stop at **16:00** according to the slides (the resource pack says 17:00). Plan for 16:00.

---

## 2. Hard rules (non-negotiable)

1. **Timestral does the forecasting.** Mistral Large 4 decides what to forecast and what to do with the answer, but the numbers come from the model. Other forecasting models are allowed only as a baseline to beat.
2. **Everything lands in ClickHouse:** raw data, every forecast (with when it was made and which model size made it), and every agent output. Any public or synthetic data is fine.
3. **Everything shows up in Langfuse.** If an agent ran, there is a trace for it.
4. **Show one backtest.** Forecast a window the model never saw and report how far off it was. Judges also score teams on a **holdout released only at judging time**.
5. **Nothing touches the real world unsupervised.** Tickets, orders and messages go to a sandbox or wait for a human to approve them.
6. **Tell us what's new.** Pre-existing code is allowed, but teams must be upfront about what was built during the event.

---

## 3. Scoring (100 points)

| Points | Criterion | What gets you there (organizers' wording) |
|---:|---|---|
| 25 | Forecast and prescription quality | A held-out backtest, recommendations an expert would sign off on, and honesty about the misses |
| 25 | Multi-agent design | Clear roles and handoffs, and agents that stop and ask before anything risky |
| 20 | Observability and evaluation | Every run traced, at least one scored evaluation, and the cost per run |
| 15 | Using ClickHouse at scale | SQL doing the heavy lifting, plenty of series, forecasts stored for later |
| 15 | Decision and impact | An action a real operator would take, with the uncertainty right next to it |

In every demo the judges check two things: **the forecasts come from Timestral**, and **every agent run shows up in Langfuse**.

Jury: AI and technical experts from Mistral and ClickHouse.

---

## 4. Demo format

Length is inconsistent between the documents: the slides say a **three-minute** demo, while the resource pack and the judging slide say **five-minute** demos. Prepare a 3-minute version.

The organizers' suggested demo flow:

1. A question, or a live trigger such as an incident the organizers inject.
2. The orchestrator's plan, and which agent takes each step.
3. The SQL and the forecast call that produced the numbers.
4. The decision with its range, for example "order 420 units to cover the q90, or 310 at the median."
5. The Langfuse trace for that exact run, with its latency and cost.

---

## 5. The stack

"Four tools, and everything else is up to you." Language, agent framework and extra libraries are each team's choice. Because every team uses the same four tools, "judging comes down to your idea and your agent design."

| Tool | Role | Notes from the organizers |
|---|---|---|
| **Timestral** | Forecasts | Mistral's time-series foundation model. "Every forecast and anomaly score comes from it, called straight from SQL, zero-shot, with a range around every step." Runs on a plain CPU. |
| **Mistral Large 4** | Orchestrating agent | Plans, delegates and decides. 1M-token context. Smaller Mistral models are fine for sub-agents. |
| **ClickHouse** | Data and SQL | Holds the data, the forecasts and the agent outputs. "Forecasting runs inside SQL." |
| **Langfuse** | Traces and scores | Traces every prompt, tool call and query, and scores evaluations. |
| LibreChat (optional) | Chat UI | Ready-made, already connected to ClickHouse and Langfuse. |

### Reference architecture (slide 7: "Start here, then make it yours")

```
┌──────────────────────────────────────────────────────────┐   ┌──────────────────────┐
│ Mistral Large 4 orchestrates                             │   │ Langfuse             │
│ Plans the work, hands out each step, makes the final call│   │ traces all of it:    │
└──────────────────────────────────────────────────────────┘   │ - every prompt and   │
        │                                                      │   tool call          │
┌──────────────┬───────────────┬──────────────┬─────────────┐  │ - every SQL query    │
│ Data agent   │ Forecast agent│ Critic       │ Drafter     │  │ - eval scores and    │
│ pulls history│ calls         │ checks the   │ drafts the  │  │   cost per run       │
│ with SQL     │ Timestral     │ range before │ order; a    │  │                      │
│              │ from SQL      │ anyone acts  │ human       │  │                      │
│              │               │              │ approves    │  │                      │
└──────────────┴───────────────┴──────────────┴─────────────┘  │                      │
        │                                                      │                      │
┌──────────────────────────────────────────────────────────┐   │                      │
│ ClickHouse: raw data, every forecast, every agent output │   │                      │
└──────────────────────────────────────────────────────────┘   └──────────────────────┘
```

How the organizers frame the three layers:

| ClickHouse | Timestral | Mistral Large 4 |
|---|---|---|
| **What happened.** Holds the history and answers questions about it fast, however big it gets. | **What happens next.** Forecasts series it has never seen, zero-shot, with a range around every step. | **What to do about it.** Reads the forecast alongside the logs, runbook and past incidents, then works out the best move. |

| | Forecast | Prescribe |
|---|---|---|
| The question | What happens next, and how sure are we? | So what should we do about it? |
| What comes out | A range for every future step | A recommended action, with the reasoning and the trade-off |
| Who does it | Timestral, called from SQL | Agents led by Mistral Large 4 |
| How you prove it | A backtest on data the model never saw | A call a domain expert would sign off on |

---

## 6. Timestral: capabilities and limits

Source: Hugging Face model card and the `mistralai/timestral` README (not the event documents).

**What it is**
- A family of zero-shot time-series foundation models, released 2026-10-14.
- Four sizes: 5M, 28M, 123M and 209M parameters.
- Inference needs only PyTorch, NumPy, `safetensors` and `huggingface_hub`, and runs on CPU or GPU.
- Weights are under a Modified MIT license. The code is Apache 2.0.

**Inputs**
- Context shape is `(series B, variates V, time T)`. `(B, T)` and `(T,)` also work.
- Context length is up to **32,768 steps**. Anything longer is truncated, keeping the most recent steps.
- `NaN` marks a missing value.
- **Multivariate:** the variates of a series are forecast jointly, for example related grid zones or the metrics of one service.
- **Covariates** condition the forecast but are not forecast themselves:
  - `past_covariates`, shape `(B, C, T)`: known over the context only.
  - `known_covariates`, shape `(B, C, T + horizon)`: known in advance, such as calendars, prices, planned deploys or weather forecasts. Rows made only of 0 and 1 are treated as indicators, for example "game on Saturday" or "deploy scheduled".
  - `categorical_past_covariates` and `categorical_known_covariates`: numeric category codes, target-encoded per series.

**Outputs**
- **21 quantiles per step:** 0.01, 0.05, 0.1, 0.15, …, 0.9, 0.95, 0.99.
- Shape is `(B, V, horizon, 21)`, with helpers `.median` and `.quantile(q)`.
- Up to **1,024 steps per forward pass**. Longer horizons are forecast block by block, feeding each block's median back as context.

**Sizes against accuracy** (lower MASE/CRPS is better; higher fev-bench score is better)

| Model | Weights | GIFT-Eval MASE | GIFT-Eval CRPS | TIME MASE | fev-bench SQL skill |
|---|---:|---:|---:|---:|---:|
| Timestral-5M | 21 MB | 0.705 | 0.479 | 0.652 | 46.19 |
| Timestral-28M | 111 MB | 0.678 | 0.461 | 0.638 | 48.42 |
| Timestral-123M | 490 MB | 0.659 | 0.448 | 0.628 | 50.18 |
| Timestral-209M | 837 MB | 0.658 | 0.446 | 0.626 | 50.39 |

The 123M model is within 0.002 MASE of the 209M at 59% of the size. The model card also lists Chronos-2, TimesFM-3 and Toto-2.0 as comparators that the 209M beats; any of them is a legitimate "baseline to beat" under rule 1.

**Open question: "called straight from SQL."** The public `timestral` repo has no ClickHouse or SQL integration (we checked). Ask the mentors whether the shared cluster exposes a Timestral SQL function. If it doesn't, the **[derived]** fallbacks are:
- a ClickHouse executable UDF that wraps the Python forecaster, or
- a Python service that pulls the history with SQL, forecasts, and inserts the results back.

CPU latency for batches of many series has not been measured yet.

---

## 7. Tracks

Pick one of five tracks or bring your own. Each comes with "a real user, data that's ready on day one and the same two jobs: forecast, then prescribe." Every dataset except ClickPy is preloaded on a **shared ClickHouse cluster**. "Treat the tracks as starting points, and if you find a better question in the data, chase it."

### Track 1: The inventory desk
- **User:** a retail buyer who restocks 10 stores every week.
- **Forecast:** daily demand for every product in every store, four weeks out.
- **Prescribe:** what to reorder, how much, and at what service level, plus what to do about the stockouts you find.
- **Data:** M5, five years of Walmart sales:
  - 3,049 products in 3 categories and 7 departments, sold in 10 stores across California, Texas and Wisconsin.
  - **30,490 daily series**, from 2011-01-29 to 2016-06-19, about 48M rows.
  - The original competition also published prices and an event calendar. The documents don't say whether those are preloaded.
- **Note:** this is the domain the organizers use for their own running examples ("game on Saturday", "order 420 units to cover the q90").

### Track 2: The on-call agent
- **User:** the engineer whose pager goes off at 3 a.m. ("Hand over a fix, not a bare alert.")
- **Forecast:** request rate, latency and errors per service, knowing when deploys are planned.
- **Prescribe:** roll back, scale up or leave it alone, and who needs to know.
- **Data:** ClickStack sample data from ClickHouse's OpenTelemetry demo store, with service logs, distributed traces, metrics and session replays.
- **Built-in scenario:** payments fail at checkout with HTTP 500 errors, and the traces lead to a full cache in the payment service.
- **Note:** during the event the organizers run a live copy and **break it in new ways for judging**, so the agent must handle incidents it has never seen.

### Track 3: The plant room
- **User:** grid operators and factories that plan around the weather.
- **Forecast:** related sensors or grid zones together, using weather and schedules.
- **Prescribe:** when to schedule maintenance, shift load or bring extra capacity online.
- **Data:**
  - `ercot`: hourly load for 8 Texas weather zones, 2004 to 2021, 1.2M rows.
  - `solar_1h`: 5,166 US solar plants, 2006, 45M rows.
  - `wind_farms_hourly`: 337 wind farms, August 2019 to July 2020, 2.9M rows.
  - `electricity_15min`: 370 customers every 15 minutes, 2011 to 2014, 42M rows.
  - `weatherbench_hourly`: global hourly weather, with the needed regions preloaded.

### Track 4: The breakout detector
- **User:** a developer relations team ("hello, it's us", meaning ClickHouse).
- **Forecast:** daily downloads for thousands of Python packages.
- **Prescribe:** which packages to integrate with, write docs for or sponsor, and which spikes to ignore.
- **Data:** ClickPy, every PyPI download.
  - `pypi.pypi` has 3.7 trillion rows.
  - `pypi.pypi_downloads_per_day` has one row per package per day since 2016-01-22.
- **Access:** **not on the shared cluster.** Query it live at `sql-clickhouse.clickhouse.com` as user `demo` with no password. It is rate-limited, so aggregate before pulling.
- Dashboard: clickpy.clickhouse.com. Code: github.com/ClickHouse/clickpy.

### Track 5: Agents watching agents
- **User:** whoever pays the LLM bill. ("Your own agents are a time series too.")
- **Forecast:** tokens, cost and latency per agent and per tool.
- **Prescribe:** switch models, cap a budget, cache more, or roll back a prompt.
- **Data:** the team's own Langfuse traces from the event: every LLM call, tool call and query, with its tokens, cost and latency, plus the evaluation scores. For more volume, run synthetic load against your own agents.

### Open track: Bring your own idea
- **Examples given:** mobility, finance operations, hospital capacity, farming.
- **Rules:** the same four tools, the same rules, and an action a real operator would take.
- **Data:**
  - `mexico_city_bikes`: 494 bike-share stations, 2011 to 2022, 39M rows.
  - `taxi_1h`: 2,428 hourly series, 2015, 1.8M rows.
  - `uber_tlc_hourly`: 262 New York City locations, January to June 2015, 1.1M rows.
  - `exchange_rate`: 8 currencies, about 7,600 days each.

The M5, energy, weather, mobility and exchange-rate datasets come from `huggingface.co/datasets/autogluon/chronos_datasets`. Each keeps its original source's license.

---

## 8. Signals from the organizers' talks

These hint at what the jury values.

- **Langfuse talk: "Your agents can fail while every metric looks green."** Their example trace:
  - A restock agent queries stale `last_year_sales` and answers "Order 1,200 units."
  - The user says "But there's a game on Saturday", and the agent is still wrong.
  - Meanwhile the metrics show 200 OK, p95 latency of 1.4 s, 0 exceptions and model confidence of 0.94.
  - An eval flags the missed signal.
  - Takeaway: they want **evals on decision quality**, not on infrastructure health.
- **Langfuse quick start:**
  - Sign up at cloud.langfuse.com and create API keys.
  - Add the Python or TypeScript SDK, or use OpenTelemetry, and trace the Mistral calls.
  - Add one scored eval and track cost per run.
  - Their loop: Trace → Monitor → Build datasets → Experiment → Evaluate → deploy (langfuse.com/academy).
- **ClickHouse:** "ClickHouse bench shows that SRE investigations involved between 6 and 27 database queries as the model iterated."
- **Mistral and ClickHouse framing:**
  - "The question has moved from 'can we forecast this?' to 'what should an agent do about it?'"
  - "Most data is history … one dataset here is 3.7 trillion rows, and it's still a normal query."
- **Closing line:** "The most useful agents of the next few years will be the unglamorous ones that see trouble coming and say so early."

---

## 9. Constraints that follow from the rules [derived]

- **The holdout is scored at judging time.** The pipeline must re-run end to end on a new window quickly. Design it as "give it a cutoff date, get forecasts, prescriptions and a backtest score" rather than as a one-off notebook.
- **Forecasts table schema:** each row needs at least the series id, the target timestamp, quantiles or median, `made_at`, `model_size`, the horizon, and the context cutoff (required by rule 2).
- **Quantiles map onto service levels.** Ordering to the q90 covers demand roughly 90% of the time, which is the newsvendor logic. This is the most direct way to put "the uncertainty right next to" the decision.
- **The agent graph needs an explicit human-approval step** before any order, ticket or message (rule 5, and 25 points for "agents that stop and ask").
- **Cost per run must be measured and shown**, through Langfuse.
- **"Plenty of series" earns points.** Forecasting in batches (Timestral's `B` dimension) across many series, with the results stored in ClickHouse, scores better than a single hand-picked series.
- **Track 2 only:** the incidents at judging time are unseen, so the agent has to generalize rather than follow a script.
- **Rule 6:** keep git history clean so "what was built today" is easy to show.

---

## 10. Logistics

### Schedule: the two documents disagree

| Item | Resource pack | Kickoff slides |
|---|---|---|
| Check-in and breakfast | 9:00 | 9:00 |
| Kick-off and briefing | 9:30 | 10:30 |
| Team formation | 9:45 | 10:45 |
| Hacking | from 10:00 | 10:00 to 16:00 |
| Lunch, and team registration closes | 12:30 | 12:30 |
| **Hard stop and submission** | **17:00** | **16:00** |
| Apéro | 17:00 to 18:00 | 16:00 |
| Round one demos, in parallel rooms by team number | 18:00 | 17:00 |
| Finalists announced | 19:30 | 19:30 (one slide says the final round starts at 19:30) |
| Final round | 20:00 | 20:00 |
| Awards | 21:00 | 20:30 (the prizes slide says 21:00) |
| End | 21:30 | 21:30 |

**Assume 16:00 for submission until someone confirms otherwise.**

### Registration, credits and help
- **Team registration:** register the team name and members by 12:30 to get a team number for judging.
- **Mistral API credits:** handed out in the Discord hackathon channels. Join at discord.com/invite/mistralai, then react to the bot in `#hackathon-access`. If you've done a Mistral hackathon before, un-react and react again.
- **ClickHouse Cloud:** $400 per hacker through the link in the organizers' resource pack (kept out of this public repository). Only new Cloud accounts qualify, and each teammate can claim their own.
- **Mentors:** engineers from Mistral, ClickHouse and Langfuse all day, with office hours on Timestral, on SQL and MCP, and on tracing and evals.
- **Event page:** luma.com/clickh-mistral-hack-paris.

### Prizes
- Top three teams: $1,000 in ClickHouse Cloud credits each.
- The winning team also gets tickets to Fulham vs Tottenham and a Fulham kit.

---

## 11. Our setup so far

- **Model weights:** all four Timestral sizes are downloaded to `models/Timestral-{5M,28M,123M,209M}/`, with SHA-256 checked against Hugging Face. A local path works with `TimestralForecaster.from_pretrained`.
- **Inference code:** a shallow clone of `mistralai/timestral` is in `vendor/timestral/`. It needs Python 3.10 or newer and torch 2.4 or newer. Nothing is installed yet.

---

## 12. Open questions to resolve on site

1. Host and credentials for the shared ClickHouse cluster, and the table names. These are not in the PDFs, so check Discord.
2. Whether the cluster exposes Timestral as a SQL function, and if so what its signature is.
3. Whether the M5 prices and event calendar are preloaded.
4. Which submission deadline (16:00 or 17:00) and which demo length (3 or 5 minutes) are authoritative.
5. The Mistral Large 4 model id in the API (docs.mistral.ai/models/mistral-large-4-0.md).
6. Langfuse: one cloud project per team, or a shared organization?

---

## 13. Links

| What | Where |
|---|---|
| Timestral code | github.com/mistralai/timestral |
| Timestral weights | huggingface.co/mistralai/Timestral-209M (also -123M, -28M, -5M) |
| Mistral Large 4 docs | docs.mistral.ai/models/mistral-large-4-0.md |
| ClickHouse docs | clickhouse.com/docs |
| LibreChat on ClickHouse | clickhouse.com/docs/products/agentic-data-stack/components/librechat |
| Langfuse docs | langfuse.com/docs (quick start at cloud.langfuse.com, course at langfuse.com/academy) |
| ClickPy | live SQL at sql-clickhouse.clickhouse.com (user `demo`); dashboard at clickpy.clickhouse.com; code at github.com/ClickHouse/clickpy |
| Track datasets | huggingface.co/datasets/autogluon/chronos_datasets |
| ClickHouse credits | link in the organizers' resource pack (not published here) |
| Discord | discord.com/invite/mistralai |
| Event page | luma.com/clickh-mistral-hack-paris |
