# Backtest results

Produced by `farmanach backtest` and scored in ClickHouse by `sql/040_backtest.sql` (per lead) and `sql/041_backtest_by_region.sql` (per region). The same statements run on the shared ClickHouse service, where the forecasts and scores are stored.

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

Not swept when this file was written. It is run once and added here.
