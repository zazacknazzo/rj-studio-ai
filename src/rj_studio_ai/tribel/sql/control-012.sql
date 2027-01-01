-- Bind a future release to a separately witnessed stopped source.
-- A legacy or demonstration preview without that evidence may only be reverted.
ALTER TABLE transition_events ADD COLUMN origin_seal text
  CHECK (origin_seal IS NULL OR origin_seal ~ '^[a-f0-9]{64}$');
