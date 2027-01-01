-- Retire credentials and webhook routes without losing the identity of
-- a verified YCloud line and its history in this one company.
CREATE TABLE whatsapp_accounts (
    channel text PRIMARY KEY,
    binding text NOT NULL
);
CREATE INDEX previous_accounts ON whatsapp_accounts(binding,channel);
INSERT INTO whatsapp_accounts(channel,binding) SELECT channel,line FROM origin_proof;
