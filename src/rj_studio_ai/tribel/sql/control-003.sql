-- Each external attempt gets a durable, non-renewable reservation.
CREATE TABLE model_reservations(
  id text PRIMARY KEY, tenant text NOT NULL REFERENCES tenants, operation text NOT NULL,
  channel text NOT NULL, purpose text NOT NULL, model text NOT NULL, tariff text NOT NULL,
  month date NOT NULL, input_ceiling int NOT NULL, output_ceiling int NOT NULL,
  max_microbrl bigint NOT NULL CHECK(max_microbrl>0), created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE(tenant,operation)
);
CREATE INDEX model_by_company ON model_reservations(tenant,month);
CREATE TABLE model_results(
  id text PRIMARY KEY REFERENCES model_reservations, outcome text NOT NULL
    CHECK (outcome IN ('ok','failed','unknown','not_started')),
  elapsed_ms int NOT NULL CHECK(elapsed_ms>=0), tokens_in int, tokens_out int,
  cost_microbrl bigint CHECK(cost_microbrl>=0), at timestamptz NOT NULL DEFAULT now(),
  CHECK ((outcome='unknown')=(cost_microbrl IS NULL))
);
CREATE TABLE model_adjustments(
  id text PRIMARY KEY REFERENCES model_reservations, cost_microbrl bigint NOT NULL
    CHECK(cost_microbrl>=0), actor text NOT NULL, at timestamptz NOT NULL DEFAULT now()
);
CREATE VIEW model_costs AS
SELECT r.id,r.tenant,r.channel,r.month,r.purpose,r.model,r.tariff,r.max_microbrl,r.created_at,
  coalesce(a.cost_microbrl,s.cost_microbrl) AS settled,
  coalesce(a.cost_microbrl,s.cost_microbrl,r.max_microbrl) AS committed,
  coalesce(s.outcome,'pending') AS outcome,s.elapsed_ms,s.tokens_in,s.tokens_out,
  (a.id IS NOT NULL) AS adjusted
FROM model_reservations r LEFT JOIN model_results s USING(id)
  LEFT JOIN model_adjustments a USING(id);
