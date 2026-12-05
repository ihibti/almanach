# Demo script (3 minutes)

Draft for stream E (issue #7). Page: `cd front && npm run dev`. Everything below runs on the seed data; the agent run and the Langfuse trace slot in at steps 2 and 5 once stream D is wired.

## The three numbers said out loud

1. **30 %**: on 18 June the chance that the most exposed plot runs short before the reel reaches it. The decision threshold is 16 %, so the forecast alone cannot decide.
2. **12 days**: the length of a round on 141 ha at 12 ha a day. That is why the decision is about the last plot, not the first.
3. **8 days**: on 20 June the page says "start"; the soil really crosses the trigger on 28 and 29 June.

## Order on screen

| Time | What the judge sees | Scoring criterion it serves |
|---|---|---|
| 0:00 | The page on **18 June 2025**: 20 real maize parcels, "Un relevé de sonde avant de décider", 30 % against the 16 % mark and the yellow band. | The problem and the decision |
| 0:30 | "Prévisions sur 14 jours": the range around every day, the chance of being below the trigger rising to the end of the horizon. Say where the numbers come from: Timestral 28M on SIM2, read from ClickHouse. | Timestral does the forecasting |
| 1:00 | "Mesure demandée": the agent asks for one probe reading and shows which reading flips the decision. Type a reading; the decision resolves and the plan appears. | Agents stop and ask |
| 1:40 | "Plan à valider": the round by sector and day, cost of the round. Click "Valider le plan"; the reel appears on the map on its days. | A human approves |
| 2:10 | Switch to **20 June 2025**: "Lancer le tour samedi 21 juin", 50 %, no question needed. Tick "Montrer ce qui s'est réellement passé ensuite": the dots cross the line on 28 and 29 June. | Evidence over polish |
| 2:40 | The Langfuse trace of the run (latency, cost, scores), then the backtest table. | Observability, backtest |

## To settle before recording

- Which reading to type at 1:00. In replays the stand-in is the next day's SIM2 value converted to a volumetric reading (design, "Asking the grower").
- Whether step 2 shows the agents' decision or the table's: until `run_farm` exists the page shows the table rule and says so.
- The trace link: needs a non-empty `trace_id` in `decisions` or `outbox`.
