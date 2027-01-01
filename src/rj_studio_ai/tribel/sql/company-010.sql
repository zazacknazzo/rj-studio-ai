-- One verified provider message per attempt, even after correcting the evidence reference.
ALTER TABLE whatsapp_checks ADD COLUMN delivery_key text CHECK(length(delivery_key)=64);
CREATE INDEX check_identity ON whatsapp_checks(attempt,delivery_key);
