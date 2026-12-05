CREATE DATABASE IF NOT EXISTS farmanach;

CREATE TABLE IF NOT EXISTS farmanach.sim2_daily (
  cell_id UInt32, date Date,
  prenei Float32, preliq Float32, t Float32, ff Float32, q Float32, dli Float32, ssi Float32, hu Float32,
  evap Float32, etp Float32, pe Float32, swi Float32, sswi_10j Nullable(Float32), drainc Float32, runc Float32,
  resr_neige Float32, resr_neige6 Float32, hteurneige Float32, hteurneige6 Float32, hteurneigex Float32,
  snow_frac Float32, ecoulement Float32, wg_racine Float32, wgi_racine Float32, tinf_h Float32, tsup_h Float32
) ENGINE = ReplacingMergeTree ORDER BY (cell_id, date);

CREATE TABLE IF NOT EXISTS farmanach.cells (
  cell_id UInt32, lambx UInt32, lamby UInt32, lat Float64, lon Float64, region LowCardinality(String),
  wilting_point Float32, field_capacity Float32
) ENGINE = ReplacingMergeTree ORDER BY cell_id;

CREATE TABLE IF NOT EXISTS farmanach.cereobs_weekly (
  crop LowCardinality(String), region LowCardinality(String), week String,
  semis Nullable(Float32), levee Nullable(Float32), stade_6_8_feuilles Nullable(Float32),
  floraison Nullable(Float32), recolte Nullable(Float32), raw String
) ENGINE = ReplacingMergeTree ORDER BY (crop, region, week);

CREATE TABLE IF NOT EXISTS farmanach.analog_years (
  cell_id UInt32, cutoff Date, analog_year UInt16, distance Float32, days_to_trigger Nullable(UInt16)
) ENGINE = ReplacingMergeTree ORDER BY (cutoff, cell_id, analog_year);

CREATE TABLE IF NOT EXISTS farmanach.nwp_previous_runs (
  cell_id UInt32, valid_date Date, variable LowCardinality(String), lead_day UInt8, value Nullable(Float32)
) ENGINE = ReplacingMergeTree ORDER BY (variable, cell_id, valid_date, lead_day);

CREATE TABLE IF NOT EXISTS farmanach.farms (
  farm_id String, name String, reel_ha_per_day Float32, equipment_synthetic UInt8 DEFAULT 1
) ENGINE = ReplacingMergeTree ORDER BY farm_id;

CREATE TABLE IF NOT EXISTS farmanach.plots (
  plot_id String, farm_id String, cell_id UInt32, area_ha Float32, crop_code LowCardinality(String),
  rpg_year UInt16, lat Float64, lon Float64
) ENGINE = ReplacingMergeTree ORDER BY (farm_id, plot_id);

CREATE TABLE IF NOT EXISTS farmanach.forecasts (
  run_id String, cell_id UInt32, variable LowCardinality(String), cutoff Date, target_date Date, lead_day UInt8,
  model_size LowCardinality(String), inputs LowCardinality(String), anchored_by String DEFAULT '',
  made_at DateTime DEFAULT now(), quantiles Array(Float32), trigger_value Float32, p_below_trigger Float32
) ENGINE = MergeTree ORDER BY (variable, inputs, model_size, cutoff, cell_id, lead_day);

CREATE TABLE IF NOT EXISTS farmanach.backtest_scores (
  season UInt16, lead_day UInt8, model_size LowCardinality(String), inputs LowCardinality(String),
  method LowCardinality(String), n UInt32, mae Float32, quantile_loss Nullable(Float32), coverage Nullable(Float32),
  onset_cases UInt32, onset_events UInt32, brier_skill Nullable(Float32), value Nullable(Float32), computed_at DateTime DEFAULT now()
) ENGINE = ReplacingMergeTree(computed_at) ORDER BY (season, lead_day, model_size, inputs, method);

CREATE TABLE IF NOT EXISTS farmanach.decisions (
  run_id String, farm_id String, plot_id String, cutoff Date, action LowCardinality(String), start_date Nullable(Date),
  probability Float32, cost_loss_ratio Float32, hinge_factor String, inputs String,
  source LowCardinality(String), trace_id String DEFAULT '', made_at DateTime DEFAULT now()
) ENGINE = MergeTree ORDER BY (cutoff, farm_id, source, run_id);

CREATE TABLE IF NOT EXISTS farmanach.agent_outputs (
  trace_id String, run_id String, agent LowCardinality(String), step UInt16, output String,
  model LowCardinality(String), tokens_in UInt32, tokens_out UInt32, cost_usd Float32, latency_ms UInt32, at DateTime DEFAULT now()
) ENGINE = MergeTree ORDER BY (run_id, step);

CREATE TABLE IF NOT EXISTS farmanach.asks (
  ask_id String, run_id String, plot_id String, kind LowCardinality(String), reason String,
  status LowCardinality(String), asked_at DateTime DEFAULT now(), value Nullable(Float32), answered_at Nullable(DateTime)
) ENGINE = ReplacingMergeTree(asked_at) ORDER BY ask_id;

CREATE TABLE IF NOT EXISTS farmanach.outbox (
  item_id String, run_id String, farm_id String, kind LowCardinality(String), payload String,
  status LowCardinality(String), decided_by String DEFAULT '', decided_at Nullable(DateTime),
  trace_id String DEFAULT '', created_at DateTime DEFAULT now()
) ENGINE = ReplacingMergeTree(created_at) ORDER BY item_id;
