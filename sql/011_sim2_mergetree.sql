-- Stream A (#2, accepted in settled plan v2): sim2_daily becomes a plain MergeTree partitioned by year.
-- Loads are idempotent per year (DROP PARTITION, then INSERT), so readers never need FINAL.
-- Safe to rerun: rebuilds the table from its current rows, deduplicated.
DROP TABLE IF EXISTS farmanach.sim2_daily_new;
CREATE TABLE farmanach.sim2_daily_new AS farmanach.sim2_daily
ENGINE = MergeTree PARTITION BY toYear(date) ORDER BY (cell_id, date);
INSERT INTO farmanach.sim2_daily_new SELECT * FROM farmanach.sim2_daily FINAL;
EXCHANGE TABLES farmanach.sim2_daily AND farmanach.sim2_daily_new;
DROP TABLE farmanach.sim2_daily_new;
