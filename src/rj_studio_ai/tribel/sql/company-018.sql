-- UTC wall clock immediately after validation of a positive provider response.
-- Neither receipt reconciliation nor a prior completion time can recreate it.
ALTER TABLE whatsapp_jobs ADD COLUMN accepted_at timestamptz
    CHECK (accepted_at IS NULL OR state='sent');
DROP INDEX automatic_completions;
CREATE INDEX automatic_acceptances ON whatsapp_jobs(accepted_at, id)
    WHERE source='assistant' AND state='sent' AND NOT reconciled_delivery;
CREATE INDEX outbound_month ON whatsapp_jobs((coalesce(accepted_at,finished_at)))
    WHERE prepared IS NOT NULL;
