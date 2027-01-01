ALTER TABLE channels ADD COLUMN last_verified timestamptz;
ALTER TABLE statistics ADD COLUMN service jsonb NOT NULL DEFAULT '{}';
CREATE INDEX open_channels ON channels(last_scan)
 WHERE state IN ('verified','requested','active','paused');
