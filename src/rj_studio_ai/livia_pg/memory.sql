-- Optional v1 extension of a dedicated lab database, installed before DML grants.
-- A conversation resolves to one provider/contact within this company.
CREATE TABLE IF NOT EXISTS relationship_cursor (
    conversation_id bigint PRIMARY KEY REFERENCES conversations(id),
    observed bigint NOT NULL DEFAULT 0,
    forgotten bigint NOT NULL DEFAULT 0 CHECK (forgotten <= observed),
    revision bigint NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS relationship_evidence (
    conversation_id bigint NOT NULL REFERENCES relationship_cursor(conversation_id),
    source_id bigint NOT NULL REFERENCES messages(id),
    slot text NOT NULL CHECK (slot IN ('dia','período','estilo','etapa','assunto','pendência')),
    evidence text NOT NULL CHECK (evidence IN ('preferência','inferência','menção','conflito','correção')),
    value text NOT NULL CHECK (length(value) BETWEEN 1 AND 128),
    observed_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL CHECK (expires_at > observed_at),
    revision bigint NOT NULL,
    replaced_by bigint REFERENCES messages(id),
    PRIMARY KEY (conversation_id, source_id, slot)
);
CREATE INDEX IF NOT EXISTS relationship_active
  ON relationship_evidence (conversation_id, slot, source_id DESC) WHERE replaced_by IS NULL;

-- Synthetic adapter contract. The application cannot turn a claim into a settlement.
CREATE TABLE IF NOT EXISTS relationship_settlements (
    receipt text PRIMARY KEY,
    source_id bigint NOT NULL REFERENCES messages(id),
    paid_at timestamptz NOT NULL,
    cents_brl bigint NOT NULL CHECK (cents_brl > 0),
    reversed_at timestamptz CHECK (reversed_at >= paid_at)
);
CREATE OR REPLACE FUNCTION require_settlement_owner() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF current_user <> pg_get_userbyid((SELECT relowner FROM pg_class WHERE oid=TG_RELID)) THEN
        RAISE EXCEPTION 'Settlement source required';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;
CREATE OR REPLACE TRIGGER settlement_owner BEFORE INSERT OR UPDATE OR DELETE
ON relationship_settlements FOR EACH ROW EXECUTE FUNCTION require_settlement_owner();
