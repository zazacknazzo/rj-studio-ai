-- Keep a stable index for the private list, including simultaneous updates.
CREATE INDEX thread_paging ON whatsapp_threads(updated_at DESC,id DESC);
CREATE INDEX thread_by_mode ON whatsapp_threads(mode,updated_at DESC,id DESC);
CREATE INDEX thread_customer ON agenda_records ((body->>'conversation')) WHERE kind='customers';
