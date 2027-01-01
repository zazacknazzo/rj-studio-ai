-- No payment instrument. Monthly invoices are reconciled manually.
ALTER TABLE tenants ADD COLUMN billing_anchor date;
ALTER TABLE tenants ADD COLUMN next_plan text REFERENCES plans;
ALTER TABLE tenants ADD COLUMN paused_at timestamptz;
CREATE TABLE platform_receipts(
  actor text NOT NULL, operation text NOT NULL, digest text NOT NULL, result jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(actor,operation)
);

CREATE TABLE invoices(
  id text PRIMARY KEY, tenant text NOT NULL REFERENCES tenants, plan text NOT NULL REFERENCES plans,
  due date NOT NULL, monthly_cents int NOT NULL CHECK(monthly_cents>0),
  revision int NOT NULL DEFAULT 1, paid_at timestamptz, created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE(tenant,due)
);
CREATE INDEX open_invoices ON invoices(due) WHERE paid_at IS NULL;
CREATE TABLE reconciliations(
  invoice text NOT NULL REFERENCES invoices, revision int NOT NULL, paid boolean NOT NULL,
  actor text NOT NULL REFERENCES principals, at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(invoice,revision)
);
CREATE TABLE commercial_history(
  seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  actor text NOT NULL, tenant text NOT NULL REFERENCES tenants,
  state text NOT NULL, plan text NOT NULL, revision int NOT NULL, at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX invoice_history ON commercial_history(tenant,seq DESC);

-- Aggregates only. Published by the operator from a read-only business transaction.
CREATE TABLE statistics(
  tenant text PRIMARY KEY REFERENCES tenants, observed_at timestamptz NOT NULL,
  month date NOT NULL, contacts int NOT NULL, conversations int NOT NULL,
  visits int NOT NULL, opportunities int NOT NULL, conversions int NOT NULL,
  requests int NOT NULL, open_tasks int NOT NULL, storage_bytes bigint NOT NULL
);
CREATE TABLE incidents(
  id text PRIMARY KEY, tenant text REFERENCES tenants, code text NOT NULL,
  level text NOT NULL CHECK (level IN ('warning','critical')),
  first_seen timestamptz NOT NULL DEFAULT now(), last_seen timestamptz NOT NULL DEFAULT now(),
  occurrences int NOT NULL DEFAULT 1, acknowledged_by text REFERENCES principals,
  acknowledged_at timestamptz, resolved_at timestamptz
);
CREATE UNIQUE INDEX one_incident ON incidents (coalesce(tenant,''),code) WHERE resolved_at IS NULL;
CREATE TABLE heartbeat(
  component text PRIMARY KEY, observed_at timestamptz NOT NULL DEFAULT now(),
  health text NOT NULL CHECK (health IN ('ok','degraded','stopped')), metrics jsonb NOT NULL
);
