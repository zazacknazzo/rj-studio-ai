CREATE TABLE whatsapp_resolutions(
 attempt text PRIMARY KEY REFERENCES whatsapp_attempts, outcome text NOT NULL,
 proof text NOT NULL, charged bigint NOT NULL, at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE whatsapp_threads ADD COLUMN history_after bigint NOT NULL DEFAULT 0;
ALTER TABLE whatsapp_receipts ADD COLUMN seen_at timestamptz NOT NULL DEFAULT clock_timestamp();
ALTER TABLE whatsapp_entries ADD COLUMN delivery_evidence_at timestamptz;
ALTER TABLE whatsapp_entries ADD COLUMN seen_at timestamptz NOT NULL DEFAULT clock_timestamp();
