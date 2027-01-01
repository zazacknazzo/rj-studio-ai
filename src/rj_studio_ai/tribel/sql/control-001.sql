-- No end-customer records, raw WhatsApp payloads or unencrypted credentials here.
CREATE TABLE principals (
  id text PRIMARY KEY, email text UNIQUE NOT NULL CHECK (email=lower(email)),
  google_sub text UNIQUE, enabled boolean NOT NULL DEFAULT true,
  verified_at timestamptz, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE challenges (
  digest text PRIMARY KEY, purpose text NOT NULL CHECK (purpose IN ('email','google')),
  address text, proof text, attempts smallint NOT NULL DEFAULT 0,
  expires_at timestamptz NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((purpose='google' AND address IS NULL AND proof IS NULL) OR
         (purpose='email' AND address IS NOT NULL AND proof IS NOT NULL))
);
CREATE INDEX challenge_expiry ON challenges(expires_at);
CREATE INDEX challenge_mail ON challenges(address);
CREATE TABLE rate_windows (
  bucket text PRIMARY KEY, expires_at timestamptz NOT NULL, uses int NOT NULL CHECK (uses>0)
);
CREATE INDEX window_expiry ON rate_windows(expires_at);
CREATE TABLE verticals (
  code text PRIMARY KEY, name text NOT NULL, modules text[] NOT NULL, guidance text NOT NULL,
  safeguards text[] NOT NULL, enabled boolean NOT NULL, revision int NOT NULL DEFAULT 1
);
CREATE TABLE plans (
  code text PRIMARY KEY, name text NOT NULL, monthly_cents int CHECK(monthly_cents>0),
  cap_microbrl bigint NOT NULL CHECK (cap_microbrl>=0),
  modules text[] NOT NULL, enabled boolean NOT NULL, revision int NOT NULL DEFAULT 1
);
CREATE TABLE tenants (
  id text PRIMARY KEY CHECK(id ~ '^[0-9a-f]{32}$'),
  name text NOT NULL, creator text NOT NULL REFERENCES principals,
  vertical text NOT NULL REFERENCES verticals, plan text NOT NULL REFERENCES plans,
  state text NOT NULL CHECK(state IN ('pending','trial','active','suspended','quarantine')),
  revision int NOT NULL DEFAULT 1, created_at timestamptz NOT NULL DEFAULT now(),
  provisioned_at timestamptz, blocked_until timestamptz, failures int NOT NULL DEFAULT 0,
  onboarding_key text NOT NULL, UNIQUE(creator,onboarding_key)
);
CREATE INDEX pending_jobs ON tenants(created_at) WHERE state='pending';
CREATE UNIQUE INDEX pending_signup ON tenants(creator) WHERE state='pending';
CREATE TABLE memberships (
  tenant text NOT NULL REFERENCES tenants, principal text NOT NULL REFERENCES principals,
  role text NOT NULL CHECK (role IN ('owner','manager','agenda')),
  enabled boolean NOT NULL, revision int NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant,principal)
);
CREATE INDEX principal_home ON memberships(principal) WHERE enabled;
CREATE UNIQUE INDEX tenant_owner ON memberships(tenant) WHERE role='owner';
CREATE TABLE sessions (
  digest text PRIMARY KEY, principal text NOT NULL REFERENCES principals,
  scope text NOT NULL CHECK(scope IN ('identity','company','tribel')),
  tenant text, membership_revision int, issued_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL, admin_binding text,
  CHECK ((scope='tribel') = (admin_binding IS NOT NULL)),
  FOREIGN KEY(tenant,principal) REFERENCES memberships(tenant,principal),
  CHECK ((scope='company' AND tenant IS NOT NULL AND membership_revision IS NOT NULL)
      OR (scope<>'company' AND tenant IS NULL AND membership_revision IS NULL))
);
CREATE INDEX session_expiry ON sessions(expires_at);
CREATE INDEX session_principal ON sessions(principal,tenant);
CREATE TABLE admin_events (
  seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(),
  actor text NOT NULL, tenant text REFERENCES tenants, event text NOT NULL, object_id text,
  revision int
);
CREATE INDEX tenant_actions ON admin_events(tenant,seq DESC);
