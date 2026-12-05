# The agent desk

How a decision is made by the agents, what is stored, and how to run it. The code is in `src/farmanach/desk/`; the HTTP layer the page calls is `src/farmanach/api.py`.

## What one run does

One run answers, for one farm on one date: start the first irrigation round, wait, or ask the grower to read a soil probe.

| Step | Who | Model | What it does |
|---|---|---|---|
| 1 | Evidence (code) | none | Reads the farm, its plots and the Timestral forecast from ClickHouse; forecasts with Timestral if that date has none; reads the soil state, the backtest scores, the archived rain forecast and the similar years |
| 2 | Forecaster | `mistral-medium-latest` | States the chance of crossing the trigger and how far to trust it, from the stored backtest scores |
| 3 | Agronomist | `mistral-medium-latest` | Recommends start or wait and lists the runbook entries it used |
| 4 | Equipment planner | `mistral-medium-latest` | Names the plot the farm's risk turns on and the constraint of the round |
| 5 | Reading check (code) | Timestral | Only inside the undecided band: three forecasts with the soil state shifted by −0.05, 0 and +0.05, to test whether a probe reading could change the action |
| 6 | Critic | `mistral-medium-latest` | Says proceed, or ask when the reading check shows a reading would change the action |
| 7 | Orchestrator | `mistral-large-4-0` | Makes the final call among the allowed actions |
| 8 | Drafter | `mistral-medium-latest` | Writes the grower's message: the work order, the question, or the review date |

## What the code enforces

- **Numbers come from code.** Probabilities, the cost-loss rule and the reel's round are computed by `farmanach.core`; agents receive them and cannot change them.
- **Typed replies.** Each agent's reply is validated against a schema (`desk/roles.py`). An invalid reply is retried once with the reason; a second failure ends the run with a review ask.
- **Grounding.** The agronomist may cite only keys of the runbook. An unknown key is rejected and retried once; a second failure files an ask with the reason "ungrounded finding".
- **When asking is allowed.** Only when the chance is within 0.15 of the cost-loss ratio, no reading has been given yet, and the reading check shows the action would change. Otherwise "ask" is not among the allowed actions.
- **Departing from the rule.** The orchestrator may choose start or wait against the cost-loss rule; the stored decision and the work order then carry both actions.

## What is stored

| Table | Rows per run |
|---|---|
| `agent_outputs` | One per model call, rejected attempts included: agent, model, tokens, latency, the reply |
| `decisions` | One per plot, `source = 'agents'`, with the Langfuse `trace_id` |
| `asks` | One when the action is ask; answering re-inserts the row as `answered` |
| `outbox` | One work order when the action is start, `pending` until the grower approves or rejects |
| `forecasts` | The reading check's forecasts (`anchored_by = 'what-if:±0.05'`) and the forecast made from a reading (`anchored_by = <ask id>`) |

Each run is one Langfuse trace named `farmanach.run`, in a session per farm and date so the ask and its answer sit together. It carries the model calls with tokens, the ClickHouse and Timestral steps, and five scores: `table_agreement`, `rule_agreement`, `asked`, `grounding`, and `hindsight_match` when what happened next is known.

## Run it

```
uv run farmanach desk --farm demo-mont-de-marsan --cutoff 2025-06-18
uv run uvicorn farmanach.api:app --port 8000
uv run farmanach clear-inbox --farm demo-mont-de-marsan
```

With the API running, `http://localhost:8000/` is a one-file demo page (`src/farmanach/console.html`): pick a date, run the agents, answer an ask with a reading, approve the work order, open the trace. It is the fallback if the React page under `front/` is not wired to the API.

The API routes are listed in `src/farmanach/api.py`: `POST /api/runs`, `POST /api/asks/{ask_id}/answer`, `POST /api/outbox/{item_id}`, `GET /api/asks`, `GET /api/outbox`, `GET /api/snapshot`, `GET /api/sensitivity`, `POST /api/reading`, `GET /api/backtest`.

A run takes 25 to 35 seconds; most of it is the Mistral Large 4 call.

## Known limits

- The similar-years table is empty on the shared service, so the agronomist gets none.
- The archived rain forecast is loaded for the demo farm's four cells only, May to July 2025.
- The backtest scores the agents read are those of the 5M model on all cells; the demo farm's forecasts use the 28M model.
- `cost_usd` in `agent_outputs` is 0: no price is applied.
