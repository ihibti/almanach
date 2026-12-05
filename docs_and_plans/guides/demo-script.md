# Demo script (3 minutes)

Final version, checked in a browser at 15:45 on the day against the shared ClickHouse, Mistral and Langfuse. Every number below is stored in ClickHouse or printed by the page.

## Before recording

Run on the machine that has the `.env` keys and the Timestral weights under `models/`.

| Step | Command or action | Expect |
|---|---|---|
| API | `uv run uvicorn farmanach.api:app --port 8000` at the repository root | `http://localhost:8000/api/health` answers |
| Page | `npm install` then `npm run dev` in `front/` | `http://localhost:5173/` shows 18 June 2025 |
| Empty inbox | `uv run farmanach clear-inbox --farm demo-mont-de-marsan` | "closed … open asks and … pending work orders" |
| Warm the model | open `http://localhost:8000/api/sensitivity?farm_id=demo-mont-de-marsan&cutoff=2025-06-10` once | JSON after a few seconds |
| Tabs | the page, the Langfuse project, `docs_and_plans/guides/backtest-results.md` on GitHub | |

If the page fails, record on `http://localhost:8000/`: the same three steps on one plain page.

## Why each tool (say one line each, at the moment it shows on screen)

| Tool | What it does here that nothing else could |
|---|---|
| **Timestral** | It is the only part that looks forward. With no training on this data it turns 57 years of soil-water history into a range for each of the next 14 days, and the chance of running short is read from that range. The agents also call it as a tool: three what-if forecasts around the probe's uncertainty, and one more from the grower's own reading. |
| **ClickHouse** | It is the memory and the referee. 205.7 million rows of soil history and 13.0 million forecasts sit in it; a whole season over France is scored against what happened in 5 seconds of SQL; the similar years are one query. The page, the agents and the backtest all read the same tables, and every decision, question and work order is a row. |
| **Mistral agents** | Five narrow roles, each checked by code: the agronomist must cite the sourced runbook or its answer is rejected, the planner must name the plot the round really ends on, the orchestrator can only choose an action the rule allows. Small models do the narrow jobs; Mistral Large 4 makes the one judgment call, act now or ask the grower. |
| **Langfuse** | It is how we know. Every run is one trace with each tool call, each agent, tokens and cost, and six scores, one of them hindsight. The 38 replay dates are a dataset with a scored experiment: 32 decided, none wrong, 6 questions asked. |

## What to show and say

| Time | On screen | Say |
|---|---|---|
| 0:00 | The page on **18 June 2025**. Header: "Un relevé de sonde avant de décider", 30 %. | "A maize grower near Mont-de-Marsan, 20 real parcels, 141 hectares, one reel that waters 12 hectares a day. A round takes 12 days, so the question is not whether the soil is dry today but whether the last plot runs short before the reel gets there. On 18 June that chance is 30 %. A pass costs 40 euros a hectare and saves 250, so the threshold is 16 %." |
| 0:25 | The 14-day forecast, then the national map. | "The forecast is Timestral on Météo-France's soil water grid: a range for every day, not one number. It is stored in ClickHouse for all 9,892 cells of France; on this date 7,904 of them are above the threshold within a week." |
| 0:45 | "Avis des agents": click **Lancer les agents pour le 18 juin**. The steps appear one by one, each with its tool; read them as they come. | "Watch the steps. ClickHouse reads the farm and gathers the evidence: 205 million rows of soil history since 1970, the similar years, the rain forecast, our own backtest scores. Three Mistral agents each take one question: can the range be trusted, what does the sourced runbook say, what does the reel's round impose. Then the agents call Timestral as a tool: three more forecasts, with the soil a little drier and a little wetter than modelled. A critic reads them, and Mistral Large 4 decides." |
| 1:15 | Result: "Relevé demandé", 30 % against 16 %. Point at the Timestral line: "plus humide de 0,05 : 4 %, attendre". | "The rule alone says start. But if the soil is slightly wetter than the model thinks, the chance falls to 4 % and the answer becomes wait. So instead of guessing, the agents ask the grower for one reading on one plot." |
| 1:25 | Type **0,20**, click **Envoyer le relevé**. First step: "Repart du relevé de la sonde". | "The reading becomes the soil state, Timestral forecasts again from it, and the agents decide again." |
| 1:50 | Result: "Commencer l'arrosage, départ le 19 juin", 71 %. Point at the score chips, then click **Valider le plan**. | "Now it is 71 %: start tomorrow, with the order of the round. The scores under it go to Langfuse: references checked, same answer as the rule, a cent and a half of model cost, and, because this is a replay, confirmed by the rest of the season. Nothing leaves without the grower's approval." |
| 2:05 | Click **Voir ces étapes dans Langfuse**. Show the same steps as spans, the tokens, the scores. Then Datasets, `onset-episodes-v1`. | "The same steps, as a trace. The 38 replay dates are a Langfuse dataset with a scored experiment: the agents decided 32 dates, none wrong, and asked 6 times, one fewer than the plain rule with its undecided band." |
| 2:30 | `backtest-results.md`, the three season tables. | "Three seasons, every cell, 13 million stored forecasts, each season scored in five seconds of SQL. Held-out 2026: error 0.050 against 0.064 for persistence at seven days, and the decision is worth 0.56 of perfect foresight. The misses: at 14 days in 2026 that falls to 0.15, and in wet 2024 persistence beats Timestral at seven days in two regions." |
| 2:50 | Back to the page, **20 June**: "Commencer l'arrosage samedi 21 juin". Tick "Montrer ce qui s'est réellement passé ensuite". | "Two days later no question is needed: start on the 21st. The soil really crossed the line on 28 June. And the long memory: since 1970, from where this farm stood on 18 June, the soil ran short within two weeks one year in five. ClickHouse answers that from 205 million rows in 30 milliseconds." |

## Closing line (15 seconds, over the block "Et demain" at the bottom of the page)

"Today it is one decision on one farm. The same loop takes more inputs: the rain forecast inside the model, which already cut our error by a fifth; connected probes instead of a typed reading; the tractor's own data, so the round is measured and shared machinery can be planned across farms; and drainage, which is already in our table, to time nitrogen so it is not washed out. What is not finished is listed in the README."

## Numbers, and where each comes from

| Number | Source |
|---|---|
| 30 % and 71 % against 16 % | the agent card (`farm_chance`, `cost_loss_ratio` of the run) |
| 40 and 250 euros a hectare | `runbook/maize_irrigation.toml`, with sources |
| 9,892 cells, 7,904 at risk on 18 June | `GET /api/national?cutoff=2025-06-18` |
| 13.0 million forecast rows, 205.7 million SIM2 rows | `system.parts` on the shared service |
| 0.050 against 0.064; 0.56; 0.15 | `backtest_scores`, season 2026, leads 7 and 14 |
| 32 decided, 0 wrong, 6 asks; table 7 asks | `experiments/agents-2025/results.jsonl` |
| About 0.015 dollars a run | `cost_usd` score on the trace |
| One year in five since 1970 (42 of 198 cell-years), 0.03 s | `sql/031_years_crossing_since_1970.sql` on the shared service |
| 2,215 cells above the threshold on 1 May 2025, 9,578 on 30 June | `GET /api/national` for each date |

## Do not say

- That the agents are better than the rule: one farm, one season, 38 dates is too small.
- That the reel is real: the parcels and the soil are real, the equipment is synthetic.
- That the reading of 0.20 was measured: it is typed for the replay.

## Submission

- Repository: `https://github.com/ihibti/almanach`
- The video
- The Langfuse project: `https://cloud.langfuse.com/project/cmxaesdir00yfad0eelk8bcg9` (the judges need to be invited to it, or the traces made public)
