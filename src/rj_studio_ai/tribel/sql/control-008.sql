-- Keep the key stable while allowing a heartbeat in parallel with authorization.
ALTER TABLE dispatch_boot ADD UNIQUE(id);
