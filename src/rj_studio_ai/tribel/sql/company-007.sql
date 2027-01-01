-- A provider acceptance is weaker than proof of sending, delivery or reading.
ALTER TABLE whatsapp_entries DROP CONSTRAINT whatsapp_entries_state_check;
ALTER TABLE whatsapp_entries ADD CONSTRAINT whatsapp_entries_state_check
 CHECK(state IN ('queued','working','held','answered','observed','draft','prepared',
 'submitting','unknown','rejected','accepted','sent','delivered','read','failed'));
ALTER TABLE whatsapp_jobs ADD COLUMN proposal jsonb;
ALTER TABLE whatsapp_jobs ADD COLUMN source text NOT NULL DEFAULT 'assistant'
 CHECK(source IN ('team','assistant'));
ALTER TABLE whatsapp_jobs ADD COLUMN initiated_by text;
ALTER TABLE whatsapp_jobs ADD COLUMN initiator_revision int;
CREATE TABLE whatsapp_attempts(
 id text PRIMARY KEY, job text NOT NULL REFERENCES whatsapp_jobs,
 kind text NOT NULL CHECK(kind IN ('model','send')), phase text NOT NULL,
 wire text NOT NULL, participant text NOT NULL, amount bigint NOT NULL,
 period text NOT NULL, hold text, at timestamptz NOT NULL DEFAULT clock_timestamp(),
 receipt text, charged bigint, settled_at timestamptz, evidence text,
 UNIQUE(job,phase)
);
CREATE INDEX unsolved_attempts ON whatsapp_attempts(at) WHERE settled_at IS NULL;
CREATE INDEX inbound_queue ON whatsapp_entries(channel,recorded_at,id) WHERE state='queued';
CREATE INDEX delivery_recovery ON whatsapp_jobs(channel,started_at)
 WHERE state IN ('working','prepared','submitting','unknown');
