-- Nullable by design. A duration we did not observe is never a zero-duration call.
ALTER TABLE whatsapp_attempts
    ADD COLUMN authorize_us bigint CHECK (authorize_us >= 0),
    ADD COLUMN external_us bigint CHECK (external_us >= 0),
    ADD COLUMN settle_us bigint CHECK (settle_us >= 0);

CREATE INDEX automatic_completions ON whatsapp_jobs(finished_at, id)
    WHERE source='assistant' AND state='sent' AND NOT reconciled_delivery;
CREATE INDEX burst_inputs ON whatsapp_entries(job, seen_at)
    WHERE actor='peer' AND job IS NOT NULL;
CREATE INDEX monthly_entries ON whatsapp_entries(seen_at);
CREATE INDEX participant_threads ON whatsapp_threads(participant);
