# Scenario experiments

Run on 2026-12-05 between 11:55 and 12:16 to choose the one scenario to build. These are throwaway spike runs on a laptop CPU, not the product backtest. The product backtest repeats them in ClickHouse over every cell.

## Verdict

**Build maize irrigation onset.** It is the only candidate where Timestral, and not the weather service, does the forecasting work.

| | Vine frost | Maize irrigation onset | Field-work windows (wheat sowing) |
|---|---|---|---|
| Timestral against its strongest baseline | Loses on error to a 30-day bias correction of the ECMWF forecast at every lead (1.14 against 1.09 °C at one day, 1.39 against 1.26 at three) | Beats persistence by 27 to 39% at 7 and 14 days, with history alone, in two seasons | No skill beyond one day without a weather forecast |
| Decision events in the test | 43 nights below −2.8 °C in 2,760 cell-days | 940 onsets in 5,130 cases (2025), 1,006 in 4,688 (2026) | About half of all days |
| Value of the decision at 7 days (1 is perfect foresight) | 0.30 at 5 days, against 0.50 for bias-corrected ECMWF | 0.82 in 2025 and 0.59 in 2026; persistence is at or below 0 | 0.04 at 5 days |
| q10 to q90 coverage (nominal 0.80) | 0.89 with the covariate | 0.82 to 0.83 | not measured |
| How often the agent would ask | not measured | 21% of cases in 2025, 33% in 2026 | not measured |
| Outside check | none found | tensiometer practice; published irrigation bulletins to compare against | Céré'Obs sowing progress follows rain, not the soil index |

None of the three is in season on 5 December, so the demo is a replay whichever is chosen.

## Setup

- **Cells:** 300 drawn at random (seed 7) from the 8,582 SIM2 cells that fall inside a French region. The other 1,310 cells of the grid lie outside the simplified region outlines.
- **History:** SIM2 from 2023-01-01 to 2026-12-04; each forecast sees the 730 days before its cutoff.
- **Model:** Timestral zero-shot, 28M unless stated, CPU.
- **Covariate tests:** 60 of the 300 cells, with ECMWF IFS forecasts from Open-Meteo Previous Runs. For target day d+k the model sees the forecast issued k days earlier.
- **Value score:** relative economic value at the sourced cost-loss ratio. 0 is the better of always acting and never acting; 1 is perfect foresight.
- **Brier skill:** against the event's base rate in the test set.

## Maize irrigation onset

Target: `SWI`. Event: `SWI` below 0.45, the FAO-56 trigger for maize. "Onset cases" are plots still above the trigger at the cutoff. Cost-loss ratio 0.16.

**2025 season, cutoffs every 2 days from 1 May to 30 June, 9,300 series, history only**

| Lead (days) | Error, Timestral | Error, persistence | Coverage |
|---:|---:|---:|---:|
| 1 | 0.009 | 0.014 | 0.81 |
| 3 | 0.024 | 0.034 | 0.81 |
| 7 | 0.042 | 0.060 | 0.84 |
| 14 | 0.065 | 0.097 | 0.83 |

| Onset within | Cases | Events | Brier skill | Value, Timestral | Value, persistence | Undecided |
|---:|---:|---:|---:|---:|---:|---:|
| 3 days | 5,130 | 449 | +0.59 | 0.82 | 0.00 | 13% |
| 7 days | 5,130 | 940 | +0.57 | 0.82 | −0.18 | 21% |
| 14 days | 5,130 | 1,696 | +0.42 | 0.58 | −1.59 | 34% |

"Undecided" is the share of cases where the probability is within 0.15 of the cost-loss ratio.

**2026 season, same protocol, by model size**

| Size | Series/s | Error at 7 d (persistence 0.064) | Error at 14 d (persistence 0.110) | Brier skill at 7 d | Value at 7 d | Value at 14 d | Undecided at 7 d |
|---|---:|---:|---:|---:|---:|---:|---:|
| 5M | 450 | 0.050 | 0.076 | +0.33 | 0.56 | 0.11 | 43% |
| 28M | 149 | 0.046 | 0.067 | +0.36 | 0.59 | 0.22 | 33% |
| 123M | 47 | 0.050 | 0.067 | +0.37 | 0.62 | 0.22 | 28% |
| 209M | 29 | 0.051 | 0.071 | +0.36 | 0.60 | 0.22 | 30% |

The 123M and 209M rows use a third of the cutoffs (3,300 series). Nothing was tuned on either season.

**What the rain forecast adds (60 cells, 2025, 1,860 series, 7-day lead)**

| Inputs | Error at 7 d | Coverage | Onset Brier skill | Onset value |
|---|---:|---:|---:|---:|
| Persistence | 0.060 | | | |
| History only | 0.043 | 0.83 | +0.58 | 0.82 |
| + observed rain and evapotranspiration over the past | 0.042 | 0.81 | +0.59 | 0.82 |
| + rain forecast, forecast values in the past as well | 0.040 | 0.85 | +0.60 | 0.82 |
| + observed rain in the past, rain forecast ahead | 0.035 | 0.63 | +0.65 | 0.77 |

Feeding observed rain for the past and forecast rain for the future cuts the error by 19% but makes the range too narrow: coverage falls from 0.83 to 0.63. The model trusts the forecast as if it were an observation. Either feed forecast values throughout, or widen the range from the stored backtest coverage.

**Misses to state in the demo**
- Skill in 2026 is lower than in 2025 (Brier skill +0.36 against +0.57 at 7 days).
- At 14 days the decision value in 2026 drops to 0.22.
- Sizes above 28M bring no gain on this target.

## Vine frost

Target: `TINF_H`. Event: below −2.8 °C (10% kill at first leaf). Cutoffs daily from 10 March to 24 April 2025.

**History only, 300 cells, 13,800 series**

| Lead (days) | Timestral | Persistence | 2-year climatology | Coverage |
|---:|---:|---:|---:|---:|
| 1 | 2.02 | 2.24 | 2.64 | 0.81 |
| 3 | 2.49 | 3.26 | 2.63 | 0.83 |
| 5 | 2.45 | 3.68 | 2.49 | 0.85 |
| 7 | 2.35 | 3.55 | 2.38 | 0.88 |

Past three days, history alone is no better than climatology.

**With the ECMWF forecast as a covariate, 60 cells, 2,760 series (error in °C)**

| Lead (days) | Timestral, history | Timestral + covariate | Raw ECMWF | ECMWF, bias-corrected over 30 days |
|---:|---:|---:|---:|---:|
| 1 | 2.08 | 1.14 | 1.27 | 1.09 |
| 3 | 2.57 | 1.39 | 1.48 | 1.26 |
| 5 | 2.52 | 1.74 | 1.78 | 1.58 |
| 7 | 2.41 | 2.08 | 2.09 | 1.95 |

- **Below −2.8 °C (33 to 43 events):** value at ratio 0.3 is 0.52 at one day, 0.28 at three and 0.30 at five for Timestral with the covariate, against 0.53, 0.46 and 0.50 for the bias-corrected forecast.
- **Below 0 °C (162 to 215 events):** Timestral with the covariate has the better probabilities: Brier skill +0.57, +0.54 and +0.43 against +0.33, +0.31 and +0.10.
- **Alignment:** `TINF_H` matches the ECMWF hourly minimum over the 24 hours ending at 18 UTC on the labelled date (correlation 0.94).

## Field-work windows

**Outside check first: what drives real sowing?** Céré'Obs weekly soft wheat sowing progress, as the share of the remaining area sown that week, over 281 region-weeks in 12 regions, autumns 2023 to 2026:

| Regional driver, same week | Spearman correlation |
|---|---:|
| Mean daily rain | −0.55 |
| Workable days (dry today, under 3 mm yesterday, under 8 mm over 3 days) | +0.50 |
| Mean `SWI` | −0.27 |

Regions sowed 22% of the remaining area in weeks with 0 or 1 workable days, and 44 to 46% in weeks with 4 or more. Field work follows rain, not the 2 m soil index.

**Forecasting rain-based workable days, history only, 300 cells, 13,500 series, October and November 2024 to 2026**

| Lead (days) | Brier skill, Timestral | Brier skill, persistence |
|---:|---:|---:|
| 1 | +0.32 | +0.16 |
| 3 | −0.03 | −0.79 |
| 5 | −0.03 | −0.91 |

The number of workable days in the next 7 is forecast worse than the seasonal mean (error 2.50 against 1.87). Without a weather forecast there is nothing to add after day one.

## Throughput on a laptop CPU

Batches of up to 512 series, 730 days of context.

| Size | Series per second |
|---|---:|
| 5M | 450 |
| 28M | 150 |
| 123M | 47 |
| 209M | 29 |
| 28M with one known covariate | 39 |

At 450 series per second, one cutoff over all 9,892 cells takes 22 seconds. The GPU path on macOS fails (the forecaster uses float64, which MPS does not support).

## Equipment telemetry

No open dataset has many machines over many months.

| Dataset | Content | Scale | Access |
|---|---|---|---|
| TUM "Agricultural Load Cycles", https://zenodo.org/records/14619787 | J1939, ISOBUS and GNSS, 54 columns at 10 Hz | 5 tractors on one farm near Munich, 143 field files, 1,245 hours | 2.78 GB, CC BY 4.0, no login |
| Purdue combine, cart and truck GPS, https://purr.purdue.edu/publications/3083/3 | GPS logs of wheat harvest | one Colorado farm, 6 harvests | 3.03 GB |
| https://github.com/lindiap/tractor-field-operations-dataset | GNSS and CAN | 1 tractor, 7 hours | 19 MB |

Equipment data in this project is therefore a synthetic operations log, labelled as synthetic.

**Who schedules shared machinery in France**
- CUMA: 10,374 cooperatives and 182,000 farmer members; harvest is shared in 80% of them (https://www.terre-net.fr/cuma/article/882316/80-ans-apres-leur-creation-pres-d-un-agriculteur-sur-deux-adhere-a-une-cuma).
- Contractors: 16,111 companies in 2024 (https://www.terre-net.fr/eta/article/891000/subventions-aux-agroequipements-il-faut-arreter-la-perfusion-juge-la-fnedt).
- Arvalis computes "jours disponibles" per operation in its J-DISTAS tool, which is not open data (https://agronomie.asso.fr/fileadmin/user_upload/debat_agronomique/2022/5_-_nicolas_rongier_-_jdistas.pdf).
