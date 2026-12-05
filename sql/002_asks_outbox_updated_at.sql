ALTER TABLE farmanach.asks ADD COLUMN IF NOT EXISTS updated_at DateTime64(3) DEFAULT now64(3);

ALTER TABLE farmanach.outbox ADD COLUMN IF NOT EXISTS updated_at DateTime64(3) DEFAULT now64(3)
