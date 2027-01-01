-- Every company starts with a deliberately empty publication.
INSERT INTO publications(version,at,document,actor)
SELECT 1,to_char(now() AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS"Z"'),
       '{"services":[]}', 'system' WHERE NOT EXISTS (SELECT FROM publications);
INSERT INTO editorial(singleton,revision,active,draft)
SELECT 1,1,1,document FROM publications WHERE version=1 ON CONFLICT DO NOTHING;

ALTER TABLE company_settings ADD COLUMN simulation_policy text;
ALTER TABLE company_settings ADD COLUMN reviewed_by text;
ALTER TABLE company_settings ADD COLUMN reviewed_at timestamptz;

CREATE TABLE operation_receipts(
  actor text NOT NULL, operation text NOT NULL, digest text NOT NULL,
  result jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(actor,operation)
);
