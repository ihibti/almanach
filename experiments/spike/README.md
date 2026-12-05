# Spike scripts

Throwaway scripts from 2026-12-05 that chose the scenario. Their results are in `docs_and_plans/guides/scenario-experiments.md`. They read files from a scratch directory and are kept as a starting point for the forecast and backtest stream, not as product code.

| Script | What it did |
|---|---|
| `mkmap.py`, `prep.py` | Mapped SIM2 cells to regions and extracted 300 sample cells per yearly file |
| `bench.py` | Timestral throughput per model size |
| `exp.py` | History-only backtests for frost, irrigation onset and field access |
| `exp2.py` | Timestral against the archived ECMWF forecast, the rain covariate, a second season and model sizes |
| `nwp.py` | Open-Meteo Previous Runs pull |
| `cereobs_check.py`, `cereobs_check2.py` | Sowing progress against soil index and rain |
| `sim2_probe.py`, `sim2_year.py` | First checks on the SIM2 files |
