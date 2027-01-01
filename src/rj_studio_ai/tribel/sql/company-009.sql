ALTER TABLE whatsapp_jobs ADD COLUMN reconciled_delivery boolean NOT NULL DEFAULT false;
CREATE TABLE whatsapp_checks(
    id bigserial PRIMARY KEY, attempt text NOT NULL REFERENCES whatsapp_attempts,
    proof text NOT NULL, status text NOT NULL, at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX observed_delivery ON whatsapp_checks(attempt,proof,id DESC);
