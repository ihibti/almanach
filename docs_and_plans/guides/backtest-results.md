# Backtest results

Produced by `farmanach backtest` and scored in ClickHouse by `sql/040_backtest.sql` (per lead) and `sql/041_backtest_by_region.sql` (per region). The same statements run on the shared ClickHouse service, where the forecasts and scores are stored: 13.0 million forecast rows for the three seasons, each season scored in 5 to 6 seconds.

## How to read the tables

- **Forecast:** Timestral 5M, zero-shot, history only (730 days of the soil wetness index of each cell), 14 days ahead, for all 9,892 SIM2 cells.
- **Dates:** every second day from 1 May to 30 June, 31 dates per season.
- **Error:** mean absolute error of the median forecast, in soil wetness index units (0 is wilting point, 1 is field capacity).
- **Persistence:** tomorrow equals today; the baseline to beat.
- **Coverage:** share of outcomes inside the forecast's 10% to 90% range; 0.80 would be exact.
- **Onset cases:** cells still above the maize trigger (0.45) on the forecast date. An onset is such a cell being below the trigger on the target date.
- **Brier skill:** 1 is perfect, 0 is no better than always forecasting the base rate.
- **Value:** what the start-or-wait decision is worth at a cost-loss ratio of 0.16. 1 is perfect foresight; 0 is the better of always starting and never starting.

## Season 2025 (development season)

4,293,128 stored forecast rows; 306,652 forecasts per lead.

| Lead (days) | Error, Timestral | Error, persistence | Coverage q10 to q90 | Onset cases | Onsets | Brier skill | Value, Timestral | Value, persistence |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.010 | 0.014 | 0.84 | 173,612 | 5,878 | 0.61 | 0.82 | 0.00 |
| 3 | 0.027 | 0.034 | 0.82 | 173,612 | 15,384 | 0.53 | 0.78 | 0.00 |
| 7 | 0.048 | 0.061 | 0.83 | 173,612 | 31,817 | 0.49 | 0.78 | -0.18 |
| 14 | 0.075 | 0.099 | 0.82 | 173,612 | 57,601 | 0.35 | 0.49 | -1.61 |

### By region, 7 days ahead

| Region | Forecasts | Error, Timestral | Error, persistence | Coverage |
|---|---:|---:|---:|---:|
| outside the region outlines | 40,610 | 0.063 | 0.073 | 0.76 |
| Auvergne-Rhône-Alpes | 34,286 | 0.059 | 0.074 | 0.81 |
| Occitanie | 35,495 | 0.053 | 0.069 | 0.81 |
| Bourgogne-Franche-Comté | 23,188 | 0.048 | 0.055 | 0.85 |
| Nouvelle-Aquitaine | 41,168 | 0.047 | 0.064 | 0.84 |
| Hauts-de-France | 15,686 | 0.047 | 0.048 | 0.79 |
| Grand Est | 27,931 | 0.045 | 0.051 | 0.85 |
| Bretagne | 13,268 | 0.042 | 0.052 | 0.78 |
| Île-de-France | 5,797 | 0.040 | 0.044 | 0.87 |
| Normandie | 14,539 | 0.039 | 0.043 | 0.85 |
| Centre-Val de Loire | 19,096 | 0.037 | 0.052 | 0.86 |
| Provence-Alpes-Côte d'Azur | 15,345 | 0.037 | 0.065 | 0.88 |
| Pays de la Loire | 15,934 | 0.035 | 0.046 | 0.87 |
| Corse | 4,309 | 0.027 | 0.066 | 0.95 |

- Timestral has the lower error in every region. The gain is close to nothing in Hauts-de-France (0.047 against 0.048) and small in Normandie and Île-de-France.
- The range is too narrow for cells outside the region outlines (coast and border cells, coverage 0.76) and in Bretagne (0.78), and too wide in Corse (0.95).

## Season 2026 (held out)

Swept and scored once, after the method was fixed on 2025. 4,293,128 stored forecast rows; 306,652 forecasts per lead.

| Lead (days) | Error, Timestral | Error, persistence | Coverage q10 to q90 | Onset cases | Onsets | Brier skill | Value, Timestral | Value, persistence |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.009 | 0.014 | 0.87 | 159,619 | 5,907 | 0.65 | 0.81 | 0.00 |
| 3 | 0.026 | 0.034 | 0.83 | 159,619 | 15,686 | 0.52 | 0.77 | 0.00 |
| 7 | 0.050 | 0.064 | 0.82 | 159,619 | 32,818 | 0.32 | 0.56 | -0.36 |
| 14 | 0.078 | 0.110 | 0.80 | 159,619 | 62,568 | 0.21 | 0.15 | -2.38 |

### By region, 7 days ahead

| Region | Forecasts | Error, Timestral | Error, persistence | Coverage |
|---|---:|---:|---:|---:|
| Auvergne-Rhône-Alpes | 34,286 | 0.064 | 0.080 | 0.80 |
| outside the region outlines | 40,610 | 0.059 | 0.069 | 0.79 |
| Bretagne | 13,268 | 0.056 | 0.066 | 0.78 |
| Île-de-France | 5,797 | 0.055 | 0.064 | 0.76 |
| Normandie | 14,539 | 0.053 | 0.059 | 0.77 |
| Hauts-de-France | 15,686 | 0.052 | 0.057 | 0.73 |
| Pays de la Loire | 15,934 | 0.051 | 0.065 | 0.82 |
| Bourgogne-Franche-Comté | 23,188 | 0.050 | 0.062 | 0.83 |
| Nouvelle-Aquitaine | 41,168 | 0.046 | 0.061 | 0.84 |
| Grand Est | 27,931 | 0.046 | 0.053 | 0.82 |
| Centre-Val de Loire | 19,096 | 0.046 | 0.060 | 0.81 |
| Occitanie | 35,495 | 0.043 | 0.062 | 0.85 |
| Provence-Alpes-Côte d'Azur | 15,345 | 0.035 | 0.060 | 0.90 |
| Corse | 4,309 | 0.027 | 0.054 | 0.90 |

- The error still beats persistence at every lead and in every region.
- The decision is worth less than in 2025: 0.56 of perfect foresight at 7 days against 0.78, and 0.15 at 14 days against 0.49. Two weeks ahead, the forecast alone is a weak basis for starting.
- The range holds: coverage 0.80 to 0.87 by lead. It is too narrow in Hauts-de-France (0.73).

## Season 2024 (a window nobody had looked at)

Run once at 14:47 on the day, directly on the shared service, as a rehearsal of a holdout handed over at judging time: 31 dates (every second day from 1 May to 30 June) plus 15 June, swept earlier as a single-date check, so 32 dates and 316,544 forecasts per lead; all 9,892 cells, same protocol. One date takes about 71 seconds end to end (read the history from ClickHouse, forecast on a laptop CPU, store the result); scoring the season takes a few seconds in SQL.

| Lead (days) | Error, Timestral | Error, persistence | Coverage q10 to q90 | Onset cases | Onsets | Brier skill | Value, Timestral | Value, persistence |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.014 | 0.018 | 0.80 | 300,242 | 1,033 | 0.59 | 0.80 | 0.00 |
| 3 | 0.036 | 0.041 | 0.76 | 300,242 | 2,840 | 0.55 | 0.78 | 0.00 |
| 7 | 0.061 | 0.066 | 0.81 | 300,242 | 5,971 | 0.47 | 0.70 | 0.00 |
| 14 | 0.080 | 0.089 | 0.89 | 300,242 | 10,902 | 0.36 | 0.56 | 0.00 |

### By region, 7 days ahead

| Region | Forecasts | Error, Timestral | Error, persistence | Coverage |
|---|---:|---:|---:|---:|
| Centre-Val de Loire | 19,712 | 0.077 | 0.078 | 0.73 |
| Nouvelle-Aquitaine | 42,496 | 0.076 | 0.083 | 0.83 |
| Pays de la Loire | 16,448 | 0.074 | 0.085 | 0.82 |
| Grand Est | 28,832 | 0.071 | 0.068 | 0.72 |
| Bourgogne-Franche-Comté | 23,936 | 0.064 | 0.061 | 0.80 |
| outside the region outlines | 41,920 | 0.060 | 0.063 | 0.81 |
| Île-de-France | 5,984 | 0.057 | 0.059 | 0.73 |
| Occitanie | 36,640 | 0.053 | 0.064 | 0.85 |
| Auvergne-Rhône-Alpes | 35,392 | 0.053 | 0.057 | 0.89 |
| Hauts-de-France | 16,192 | 0.053 | 0.056 | 0.73 |
| Bretagne | 13,696 | 0.052 | 0.060 | 0.79 |
| Normandie | 15,008 | 0.049 | 0.057 | 0.79 |
| Corse | 4,448 | 0.047 | 0.059 | 0.86 |
| Provence-Alpes-Côte d'Azur | 15,840 | 0.047 | 0.061 | 0.87 |

- **A wet season:** 7 days ahead, 2.0 % of the onset cases crossed the trigger (5,971 of 300,242), against 18 % in 2025 (31,817 of 173,612).
- **Error:** it beats persistence at every lead nationally, but by less than in 2025: 0.061 against 0.066 at 7 days (2025: 0.048 against 0.061). **In two regions persistence wins at 7 days**: Grand Est (0.068 against 0.071) and Bourgogne-Franche-Comté (0.061 against 0.064). These are the only region-season pairs so far where the forecast loses to "nothing changes".
- **Decision value:** 0.70 of perfect foresight at 7 days and 0.56 at 14 days, between 2025 (0.78, 0.49) and 2026 (0.56, 0.15). With few cells crossing, the cost-loss rule mostly says "wait", and the forecast rarely has to overturn it.
- **Range:** coverage 0.76 to 0.89 by lead; too narrow in Grand Est (0.72), Centre-Val de Loire, Île-de-France and Hauts-de-France (0.73).

## ClickHouse at scale: what was measured on the day

Every time below was measured on 2026-12-05 on the shared ClickHouse Cloud service (26.6) unless marked local. `sim2_daily` is a plain `MergeTree` partitioned by year and sorted by `(cell_id, date)`.

| Operation | Size | Time |
|---|---|---:|
| Load SIM2 2022 to 2026 from Météo-France, server-side through `url()` | 5 yearly files, 17.8 M rows | 23 s |
| Load SIM2 1970 to 2021, 4 years at a time | 52 yearly files, 188 M rows | 158 s |
| Similar past years for one date, every cell (`sql/030`) | 9,892 cells × up to 55 years, ±15 days | 5.7 to 8.1 s |
| Years since 1970 in which the demo farm crossed the trigger within 14 days of 18 June (`sql/031`) | reads 1.8 M of 205.7 M rows | 0.03 s |
| National map for one date (`GET /api/national`) | 9,892 cells with position and region | 0.5 s |
| Score one season against persistence (`sql/040`) | about 310,000 forecasts per lead, 14 leads | about 5 s |
| One holdout cutoff end to end: read 730 days, Timestral 5M, store (local, RTX 3050) | 9,892 cells × 14 leads × 21 quantiles | 10 s |

Limits found on the way: years before 1970 do not fit the `Date` column, so the history starts in 1970; two loads of the same years started at the same minute doubled 14 partitions, found by counting rows per year and fixed by reloading each year once; the archived rain forecasts stop at 201 cells because Open-Meteo's daily quota is per IP and the venue shared one.

## Decisions on the demo farm, season 2025

The 38 replay dates of the demo farm (20 real maize parcels near Mont-de-Marsan, 28M forecasts), every second day from 1 May to 14 July 2025. Produced by `python -m farmanach.desk.experiment`; one row per date in `experiments/agents-2025/results.jsonl`, each with its Langfuse trace id.

"Right" and "wrong" compare a start or wait with the action that the realized soil water justifies (hindsight). An ask is counted apart.

| Method | Dates | Decided right | Decided wrong | Asks | Asks where the rule alone was wrong |
|---|---:|---:|---:|---:|---:|
| Table with the undecided band | 38 | 31 | 0 | 7 | 1 |
| Cost-loss rule, never asks | 38 | 37 | 1 | 0 | 0 |
| Agents | 38 | 32 | 0 | 6 | 1 |

Dates where a method asked:

| Date | Table | Cost-loss rule | Agents | Hindsight |
|---|---|---|---|---|
| 2025-05-29 | ask | wait | wait | wait |
| 2025-05-31 | ask | wait | ask | wait |
| 2025-06-10 | ask | wait | ask | wait |
| 2025-06-12 | ask | wait | ask | wait |
| 2025-06-14 | ask | wait | ask | wait |
| 2025-06-16 | ask | wait | ask | start |
| 2025-06-18 | ask | start | ask | start |

- **What the agents changed:** one ask fewer than the table (6 against 7). On 2025-05-29 the three what-if forecasts gave the same action at every reading, so the desk decided instead of asking. No decision went against the cost-loss rule (0 of 38).
- **What they did not change:** inside the undecided band a probe reading within ±0.05 could change the action on almost every date, so the agents ask nearly as often as the table.
- **The one date the rule alone gets wrong** is 16 June (it waits; hindsight says start). The table and the agents both ask on that date.
- **Sample:** one farm, one season, 38 dates. This shows the desk is consistent with the rule and never wrong on a decided date; it is too small to show that it is better.

### Cost and reliability of the 38 runs

- 242 model calls, 227,552 tokens in and 94,495 out; median run 21 seconds, most of it the Mistral Large 4 call.
- 14 replies were rejected by the checks and accepted on the one retry: each time the agronomist had cited a computed input (`farm_chance`, `rule_action`) as if it were a runbook entry. No run ended in a review ask.
- Langfuse shows the tokens of every call but no cost: the project has no price for these two models.
