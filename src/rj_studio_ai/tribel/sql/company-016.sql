-- Before 016 a stop on a second verified line was respected by both
-- senders but could leave an older thread in a misleading manual state.
-- Repair the projections, without touching receipts or uncertain deliveries.
UPDATE whatsapp_threads t
SET mode='stopped', reason='stop', stopped_at=s.stopped_at, pending=NULL,
    revision=revision+1, updated_at=clock_timestamp()
FROM whatsapp_stops s
WHERE t.participant=s.participant AND t.mode<>'stopped';

UPDATE whatsapp_entries e SET state='held'
FROM whatsapp_threads t
WHERE e.thread=t.id AND t.mode='stopped' AND e.state IN ('queued','working','prepared')
  AND NOT EXISTS (SELECT FROM whatsapp_jobs j WHERE j.id=e.job AND j.state IN ('submitting','unknown'));

UPDATE whatsapp_jobs j SET state='cancelled', reason='stop', finished_at=clock_timestamp()
FROM whatsapp_threads t
WHERE j.thread=t.id AND t.mode='stopped' AND j.state IN ('working','prepared');

UPDATE whatsapp_reviews r SET closed_at=clock_timestamp(), closed_by='contact.stop'
FROM whatsapp_threads t
WHERE r.thread=t.id AND t.mode='stopped' AND r.closed_at IS NULL;
