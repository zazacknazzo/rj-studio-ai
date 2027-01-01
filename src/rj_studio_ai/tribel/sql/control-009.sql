-- A cut must never zero the balance already committed on another authority.
CREATE TABLE origin_imports (
    tenant text PRIMARY KEY REFERENCES tenants,
    origin text UNIQUE NOT NULL, proof text NOT NULL, edition text NOT NULL,
    snapshot text NOT NULL, contract text NOT NULL, line text NOT NULL,
    cap bigint NOT NULL CHECK(cap>0),
    period date NOT NULL, used bigint NOT NULL CHECK(used>=0 AND used<=cap),
    estimated bigint NOT NULL CHECK(estimated>=0 AND estimated<=used),
    counts jsonb NOT NULL, staged_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE transition_events (
    id bigserial PRIMARY KEY, tenant text NOT NULL REFERENCES origin_imports(tenant),
    operation text NOT NULL UNIQUE, state text NOT NULL CHECK(state IN ('preview','reverted','released')),
    proof text NOT NULL, at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(tenant,state)
);
