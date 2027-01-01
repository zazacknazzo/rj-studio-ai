-- A later handback must not erase the boundary seen by an earlier entry.
-- NULL preserves uncertainty for rows captured before this edition. The
-- offline upgrade rechecks explicit refusals in the same transaction.
ALTER TABLE whatsapp_entries ADD COLUMN context_after bigint
    CHECK (context_after IS NULL OR (context_after >= 0 AND context_after < id));
