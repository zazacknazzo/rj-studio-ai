-- Evidence of incompatible statuses remains even after operational resolution.
CREATE TABLE whatsapp_conflicts(
  id text PRIMARY KEY, thread text NOT NULL REFERENCES whatsapp_threads,
  entry bigint NOT NULL REFERENCES whatsapp_entries, evidence text NOT NULL,
  first_seen timestamptz NOT NULL DEFAULT now(), resolution text,
  resolved_by text, resolved_at timestamptz,
  UNIQUE (entry,evidence)
);
CREATE INDEX conflict_queue ON whatsapp_conflicts(thread) WHERE resolution IS NULL;
