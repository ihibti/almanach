ALTER TABLE farmanach.decisions ADD COLUMN IF NOT EXISTS watered_on Nullable(Date) AFTER start_date;
