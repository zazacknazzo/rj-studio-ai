-- Provider identities, customer content and the actual outbox stay in one business.
CREATE TABLE whatsapp_threads(
 id text PRIMARY KEY REFERENCES conversation_operation_ids(opaque_id),
 channel text NOT NULL, peer text NOT NULL, participant text NOT NULL,
 mode text NOT NULL DEFAULT 'auto' CHECK(mode IN ('auto','human','stopped')),
 revision int NOT NULL DEFAULT 1, updated_at timestamptz NOT NULL DEFAULT now(),
 last_inbound timestamptz, latest_at timestamptz, stopped_at timestamptz, stop_sent boolean NOT NULL DEFAULT false,
 reason text, pending jsonb, UNIQUE(channel,peer)
);
CREATE TABLE whatsapp_events(
 seq bigserial PRIMARY KEY, channel text NOT NULL, event_key text NOT NULL,
 kind text NOT NULL, provider_key text NOT NULL,
 at timestamptz NOT NULL, recorded_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(channel,event_key)
);
CREATE TABLE whatsapp_entries(
 id bigserial PRIMARY KEY, thread text NOT NULL REFERENCES whatsapp_threads,
 channel text NOT NULL, actor text NOT NULL CHECK(actor IN ('peer','human','assistant','team')),
 identity text NOT NULL, happened_at timestamptz NOT NULL, recorded_at timestamptz NOT NULL DEFAULT now(),
 body text NOT NULL, epoch text, job text,
 state text NOT NULL CHECK(state IN ('queued','working','held','answered','observed',
 'draft','prepared','submitting','unknown','rejected','sent','delivered','read','failed')),
 external_id text, outcome_at timestamptz, UNIQUE(channel,actor,identity)
);
CREATE INDEX thread_entries ON whatsapp_entries(thread,id DESC);
CREATE UNIQUE INDEX external_mapping ON whatsapp_entries(channel,external_id)
 WHERE external_id IS NOT NULL;
CREATE TABLE whatsapp_aliases(
 channel text NOT NULL, origin text NOT NULL, namespace text NOT NULL, alias text NOT NULL,
 entry bigint NOT NULL REFERENCES whatsapp_entries, PRIMARY KEY(channel,origin,namespace,alias)
);
CREATE TABLE whatsapp_jobs(
 id text PRIMARY KEY, thread text NOT NULL REFERENCES whatsapp_threads, revision int NOT NULL,
 channel text NOT NULL, epoch text NOT NULL, leader bigint NOT NULL REFERENCES whatsapp_entries,
 state text NOT NULL CHECK(state IN ('working','review','prepared','submitting',
 'cancelled','unknown','rejected','sent')), reason text, token text NOT NULL,
 prepared bigint REFERENCES whatsapp_entries, started_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz,
 effect jsonb, UNIQUE(leader)
);
CREATE UNIQUE INDEX active_thread_job ON whatsapp_jobs(thread)
 WHERE state IN ('working','prepared','submitting','unknown');
ALTER TABLE whatsapp_entries ADD FOREIGN KEY(job) REFERENCES whatsapp_jobs DEFERRABLE;
CREATE TABLE whatsapp_receipts(
 id bigserial PRIMARY KEY, channel text NOT NULL, event_key text NOT NULL,
 delivery text NOT NULL, peer text NOT NULL, state text NOT NULL, at timestamptz NOT NULL,
 UNIQUE(channel,event_key)
);
CREATE INDEX delivery_events ON whatsapp_receipts(channel,delivery,peer,at);
CREATE TABLE whatsapp_stops(
 participant text PRIMARY KEY, stopped_at timestamptz NOT NULL DEFAULT now(),
 witnessed boolean NOT NULL DEFAULT false
);
CREATE TABLE whatsapp_reviews(
 id text PRIMARY KEY, thread text NOT NULL REFERENCES whatsapp_threads,
 reason text NOT NULL, opened_at timestamptz NOT NULL DEFAULT now(),
 closed_at timestamptz, closed_by text
);
CREATE UNIQUE INDEX open_review ON whatsapp_reviews(thread) WHERE closed_at IS NULL;
