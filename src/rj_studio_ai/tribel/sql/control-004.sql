-- One primary line today. The webhook never selects a business from JSON.
CREATE TABLE channels(
 id text PRIMARY KEY, tenant text NOT NULL REFERENCES tenants, position int NOT NULL CHECK(position>0),
 revision int NOT NULL DEFAULT 1, state text NOT NULL CHECK(state IN
    ('awaiting','verified','requested','active','paused','retired')),
 route text NOT NULL UNIQUE, phone_key text NOT NULL, suffix text NOT NULL,
 credentials bytea NOT NULL, challenge text, challenge_until timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(), verified_at timestamptz,
 epoch text, worker text, policy text, config_revision int, tenant_revision int, cap bigint,
 activated_at timestamptz, expires_at timestamptz, wake_at timestamptz, last_scan timestamptz,
 CHECK (state<>'active' OR (verified_at IS NOT NULL AND epoch IS NOT NULL
    AND activated_at IS NOT NULL AND expires_at IS NOT NULL AND worker IS NOT NULL
    AND policy IS NOT NULL AND tenant_revision IS NOT NULL AND config_revision IS NOT NULL))
);
CREATE UNIQUE INDEX channel_position ON channels(tenant,position) WHERE state<>'retired';
CREATE UNIQUE INDEX phone_owner ON channels(phone_key)
 WHERE state NOT IN ('awaiting','retired');
CREATE INDEX next_channel ON channels(wake_at,last_scan) WHERE state='active';
CREATE TABLE dispatch_boot(
    singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
    id text NOT NULL, started_at timestamptz NOT NULL DEFAULT now(), seen_at timestamptz NOT NULL
);
CREATE TABLE channel_audit(
 seq bigserial PRIMARY KEY, actor text NOT NULL, tenant text NOT NULL REFERENCES tenants,
 action text NOT NULL, channel text NOT NULL REFERENCES channels, revision int NOT NULL,
 at timestamptz NOT NULL DEFAULT now()
);
