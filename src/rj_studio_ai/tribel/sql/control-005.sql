-- A scheduled change edits billing, not the live service grant.
ALTER TABLE tenants ADD COLUMN effective_revision int NOT NULL DEFAULT 1;
UPDATE tenants SET effective_revision=revision;
CREATE UNIQUE INDEX one_demo_per_owner ON tenants(creator)
  WHERE state IN ('pending','trial') OR (state='suspended' AND plan='sandbox');
ALTER TABLE channels ADD UNIQUE(tenant,id);
ALTER TABLE model_reservations ADD FOREIGN KEY(tenant,channel) REFERENCES channels(tenant,id);
ALTER TABLE commercial_history ADD COLUMN next_plan text REFERENCES plans;
ALTER TABLE commercial_history ADD COLUMN action text;
CREATE INDEX invoice_date_cursor ON invoices(due DESC,id DESC);
