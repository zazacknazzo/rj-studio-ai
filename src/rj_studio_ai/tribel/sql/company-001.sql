CREATE TABLE company_settings (
  singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
  revision int NOT NULL DEFAULT 1, details jsonb NOT NULL DEFAULT '{}',
  simulation_revision int, configured_at timestamptz
);
INSERT INTO company_settings(singleton) VALUES(true);
CREATE TABLE company_events (
  seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(),
  actor text NOT NULL, event text NOT NULL, object_id text
);
