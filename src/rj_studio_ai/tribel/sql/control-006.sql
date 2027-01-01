ALTER TABLE channels ADD COLUMN requested_at timestamptz;
ALTER TABLE channels ADD COLUMN authority_revision int;
ALTER TABLE channels ADD COLUMN calls int;
ALTER TABLE channels ADD COLUMN sends int;
CREATE TABLE revocations(
 tenant text NOT NULL REFERENCES tenants, channel text NOT NULL REFERENCES channels,
 epoch text PRIMARY KEY, queued_at timestamptz NOT NULL DEFAULT now(),
 handled_at timestamptz, last_attempt timestamptz
);
CREATE INDEX pending_revocations ON revocations(queued_at) WHERE handled_at IS NULL;
CREATE FUNCTION request_remote_pause() RETURNS trigger
 LANGUAGE plpgsql SET search_path = pg_catalog,public AS $$
BEGIN
  IF OLD.state IN ('active','requested') AND NEW.state IN ('paused','retired') THEN
    INSERT INTO revocations(tenant,channel,epoch)
        VALUES(OLD.tenant,OLD.id,OLD.epoch) ON CONFLICT DO NOTHING;
  END IF;
  RETURN NEW;
END;
$$;
CREATE TRIGGER pause_mirror AFTER UPDATE ON channels
  FOR EACH ROW EXECUTE FUNCTION request_remote_pause();
