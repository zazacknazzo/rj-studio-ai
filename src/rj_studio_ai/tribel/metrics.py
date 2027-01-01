"""Aggregated service levels for one business. No bodies, names or addresses."""

from psycopg.rows import dict_row


def backlog(db):
    """Only pending inbound messages. Time begins at the local receipt, including across months."""
    with db.cursor(row_factory=dict_row) as cur:
        return cur.execute("""SELECT count(*) AS waiting,
            count(DISTINCT thread) AS waiting_threads,
            count(*) FILTER (WHERE seen_at<now()-interval '1 minute') AS late,
            CASE WHEN count(*)>0 THEN greatest(0,
                floor(extract(epoch FROM now()-min(seen_at))*1000)::bigint) END AS oldest_ms,
            count(DISTINCT thread)>=3 AND min(seen_at)<=now()-interval '8 seconds' AS pressure
            FROM whatsapp_entries WHERE state='queued'""").fetchone()


def service(db):
    with db.cursor(row_factory=dict_row) as cur:
        return (
            cur.execute("""WITH period AS (
            SELECT date_trunc('month',now() AT TIME ZONE zone) AT TIME ZONE zone AS since
            FROM agenda_control
          ), recent AS MATERIALIZED (
            SELECT state,actor,job,seen_at FROM whatsapp_entries,period WHERE seen_at>=since
          ), latency AS (
            SELECT round(extract(epoch FROM (j.finished_at - min(e.seen_at)))*1000)::bigint AS ms
            FROM whatsapp_jobs j JOIN recent e ON e.job=j.id
            WHERE j.source='assistant' AND j.state='sent' AND e.actor='peer'
                  AND NOT j.reconciled_delivery AND j.finished_at>=e.seen_at
            GROUP BY j.id,j.finished_at
          )
          SELECT (SELECT count(*) FROM recent WHERE actor='peer') AS incoming,
            (SELECT count(*) FROM recent WHERE actor IN ('team','assistant')
              AND state IN ('accepted','sent','delivered','read','failed')) AS accepted,
            (SELECT count(*) FROM recent WHERE actor IN ('team','assistant')
              AND state IN ('delivered','read')) AS delivered,
            (SELECT count(*) FROM recent WHERE actor IN ('team','assistant')
              AND state='read') AS read,
            (SELECT count(*) FROM recent WHERE state IN ('failed','rejected')) AS failed,
            (SELECT count(*) FROM whatsapp_threads WHERE mode='human') AS human,
            (SELECT count(*) FROM whatsapp_reviews WHERE closed_at IS NULL) AS reviews,
            (SELECT count(*) FROM whatsapp_conflicts WHERE resolution IS NULL) AS conflicts,
            (SELECT count(*) FROM whatsapp_attempts WHERE settled_at IS NULL
                AND (evidence='unknown' OR at<now()-interval '2 minutes')) AS unsettled,
            (SELECT count(*) FROM whatsapp_jobs WHERE state='unknown') AS uncertain,
            count(ms) AS sample,
            count(ms) FILTER(WHERE ms<8000) AS under_eight_seconds,
            percentile_disc(0.50) WITHIN GROUP (ORDER BY ms) AS median_ms,
            percentile_disc(0.95) WITHIN GROUP (ORDER BY ms) AS p95_ms FROM latency""").fetchone()
            | backlog(db)
        )
