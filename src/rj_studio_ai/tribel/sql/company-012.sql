-- Invalidate an open confirmation or a prepared send when the desk changes the
-- identity behind a conversation, including a move to a different customer.
CREATE FUNCTION tribel_contact_edited() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  prev text;
  next_id text;
  customer_id text;
BEGIN
  IF TG_TABLE_NAME='crm_contacts' THEN
    IF TG_OP='UPDATE' AND (OLD.conversation,OLD.id,OLD.name,OLD.phone)
      IS NOT DISTINCT FROM (NEW.conversation,NEW.id,NEW.name,NEW.phone)
    THEN RETURN NULL; END IF;
    IF TG_OP <> 'INSERT' THEN prev:=OLD.conversation; END IF;
    IF TG_OP <> 'DELETE' THEN next_id:=NEW.conversation; END IF;
  ELSIF TG_TABLE_NAME='agenda_records' THEN
    IF TG_OP='UPDATE' AND (OLD.kind,OLD.id,OLD.body->>'conversation',
              OLD.body->>'name',OLD.body->>'phone')
      IS NOT DISTINCT FROM (NEW.kind,NEW.id,NEW.body->>'conversation',
              NEW.body->>'name',NEW.body->>'phone')
    THEN RETURN NULL; END IF;
    IF TG_OP<>'INSERT' AND OLD.kind='customers' THEN prev:=OLD.body->>'conversation'; END IF;
    IF TG_OP<>'DELETE' AND NEW.kind='customers' THEN next_id:=NEW.body->>'conversation'; END IF;
  ELSE
    IF (coalesce(OLD.body->>'kind','customer'),coalesce(OLD.body->>'identityReview','false'))
       IS NOT DISTINCT FROM
       (coalesce(NEW.body->>'kind','customer'),coalesce(NEW.body->>'identityReview','false'))
    THEN RETURN NULL; END IF;
    customer_id:=coalesce(NEW.id,OLD.id);
    SELECT conversation INTO prev FROM crm_contacts WHERE id=customer_id;
    SELECT body->>'conversation' INTO next_id FROM agenda_records
         WHERE kind='customers' AND id=customer_id;
  END IF;
  IF prev IS NOT NULL OR next_id IS NOT NULL THEN
    UPDATE whatsapp_threads SET revision=revision+1,updated_at=clock_timestamp(),pending=NULL
      WHERE id IN (prev,next_id) AND id IS DISTINCT FROM current_setting('tribel.effect_thread',true);
  END IF;
  RETURN NULL;
END;
$$;
CREATE TRIGGER tribel_contact_revision AFTER INSERT OR UPDATE OR DELETE ON crm_contacts
  FOR EACH ROW EXECUTE FUNCTION tribel_contact_edited();
CREATE TRIGGER tribel_customer_revision AFTER INSERT OR UPDATE OR DELETE ON agenda_records
  FOR EACH ROW EXECUTE FUNCTION tribel_contact_edited();
CREATE TRIGGER tribel_profile_revision AFTER INSERT OR UPDATE OR DELETE ON crm_profiles
  FOR EACH ROW EXECUTE FUNCTION tribel_contact_edited();

-- All preparations that predate the new identity guard need a fresh review.
UPDATE whatsapp_threads SET revision=revision+1,pending=NULL
  WHERE mode='human' OR pending IS NOT NULL;
UPDATE whatsapp_reviews r SET closed_at=now(),closed_by='contact.stop'
  FROM whatsapp_threads t WHERE r.thread=t.id AND t.mode='stopped' AND r.closed_at IS NULL;
