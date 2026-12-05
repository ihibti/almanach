# Farmalmanach

A farm advisory desk that acts before the problem shows up. Timestral forecasts the state of each plot (root-zone water, minimum temperature) with a range around every day. Agents led by Mistral Large 4 turn those ranges into a prescription an agronomist would sign: irrigate or hold, protect against frost or not, stay off the field or go. When the range is too wide to decide, the agent asks the grower for a measurement instead of guessing.

Built on 2026-12-05 at "Ahead of Time", the Mistral and ClickHouse hackathon in Paris (open track, farming).

## Status

Design draft, no product code yet. Everything in this repository was written during the event.

## Where things are

| Path | What |
|---|---|
| `docs_and_plans/guides/event-brief.md` | Rules, scoring and stack of the hackathon |
| `docs_and_plans/guides/data-sources.md` | Every data source we checked today, with working URLs and gotchas |
| `docs_and_plans/guides/agronomic-runbook.md` | Sourced thresholds that map a forecast to an action |
| `docs_and_plans/work/doing/2026-12-05-almanach-design.md` | The design, the storage contract and the five workstreams |

## Local setup

Model weights and the Timestral inference code are not committed.

```
git clone https://github.com/mistralai/timestral vendor/timestral
```

Weights come from `huggingface.co/mistralai/Timestral-{5M,28M,123M,209M}`; put each under `models/Timestral-<size>/`. `TimestralForecaster.from_pretrained` accepts that local path.

Secrets (Mistral, ClickHouse, Langfuse) go in `.env`, which is ignored by git.
