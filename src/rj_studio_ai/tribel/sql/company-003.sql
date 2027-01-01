-- Immutable reports and human decisions. An edit never replaces an accepted scope.
CREATE TABLE cases(
  id text PRIMARY KEY, customer text NOT NULL, kind text NOT NULL,
  title text NOT NULL, approved int, revision int NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(), closed_at timestamptz
);
CREATE INDEX customer_cases ON cases(customer,closed_at);
CREATE TABLE case_proposals(
  id text NOT NULL REFERENCES cases, proposal int NOT NULL, based_on int,
  actor text NOT NULL, source text NOT NULL, source_date date NOT NULL,
  fields jsonb NOT NULL, reason text NOT NULL, task text UNIQUE NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(id,proposal), FOREIGN KEY(id,based_on) REFERENCES case_proposals(id,proposal)
);
CREATE TABLE case_decisions(
  id text NOT NULL, proposal int NOT NULL, actor text NOT NULL, accepted boolean NOT NULL,
  notes text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(id,proposal), FOREIGN KEY(id,proposal) REFERENCES case_proposals
);
ALTER TABLE cases ADD FOREIGN KEY (id,approved) REFERENCES case_proposals;
