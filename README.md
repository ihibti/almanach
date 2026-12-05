# Farmanach

A farm advisory desk that acts before the problem shows up, built around one decision: when to start irrigating maize. Timestral forecasts each plot's root-zone water two weeks ahead, with a range around every day. Agents led by Mistral Large 4 combine that range with the rain forecast, the crop stage, the cost of a pass and the capacity of the irrigation equipment into a start date an agronomist would sign. When the range is too wide to decide, the agent asks the grower to read the soil probes instead of guessing.

Built on 2026-12-05 at "Ahead of Time", the Mistral and ClickHouse hackathon in Paris (open track, farming).

## Status

Design draft, no product code yet. Everything in this repository was written during the event.

## Where things are

| Path | What |
|---|---|
| `docs_and_plans/guides/event-brief.md` | Rules, scoring and stack of the hackathon |
| `docs_and_plans/guides/data-sources.md` | Every data source we checked today, with working URLs and gotchas |
| `docs_and_plans/guides/agronomic-runbook.md` | Sourced thresholds that map a forecast to an action |
| `docs_and_plans/guides/scenario-experiments.md` | The measurements that chose the scenario: three candidates on 300 cells |
| `docs_and_plans/work/doing/2026-12-05-farmanach-design.md` | The design, the storage contract and the five workstreams |

## Local setup

Model weights and the Timestral inference code are not committed.

```
git clone https://github.com/mistralai/timestral vendor/timestral
```

Weights come from `huggingface.co/mistralai/Timestral-{5M,28M,123M,209M}`; put each under `models/Timestral-<size>/`. `TimestralForecaster.from_pretrained` accepts that local path.

Secrets (Mistral, ClickHouse, Langfuse) go in `.env`, which is ignored by git.
