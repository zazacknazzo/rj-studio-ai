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
        return cur.execute("""WITH period AS (
            SELECT date_trunc('month',now() AT TIME ZONE zone) AT TIME ZONE zone AS since
            FROM agenda_control
          ), recent AS MATERIALIZED (
            SELECT e.state,e.actor FROM whatsapp_entries e,period
            WHERE (e.actor='peer' OR e.job IS NULL) AND e.seen_at>=since
            UNION ALL
            SELECT e.state,e.actor FROM whatsapp_jobs j
            JOIN whatsapp_entries e ON e.id=j.prepared AND e.job=j.id CROSS JOIN period
            WHERE j.prepared IS NOT NULL AND coalesce(j.accepted_at,j.finished_at)>=since
              AND e.actor IN ('assistant','team')
          ), latency AS MATERIALIZED (
            -- The completed reply belongs to this month. Include its entire
            -- burst even if its first message arrived just before midnight.
            SELECT j.id, coalesce(j.response_class,'unclassified') AS response_class,
                bool_or(earlier.id IS NOT NULL) AS regrouped,
                (extract(epoch FROM (j.accepted_at-min(e.seen_at)))*1000000)::bigint AS total_us,
                (extract(epoch FROM (j.started_at-min(e.seen_at)))*1000000)::bigint AS queue_us
            FROM whatsapp_jobs j JOIN whatsapp_entries e ON e.job=j.id
            LEFT JOIN whatsapp_jobs earlier ON earlier.leader=e.id AND earlier.id<>j.id
            CROSS JOIN period
            WHERE j.source='assistant' AND j.state='sent' AND e.actor='peer'
              AND NOT j.reconciled_delivery AND j.accepted_at>=since AND j.accepted_at<=now()
            GROUP BY j.id,j.started_at,j.accepted_at HAVING max(e.seen_at)<=j.accepted_at
          ), categories AS (
            SELECT grouping(response_class) AS overall, response_class, count(*) AS sample,
                count(*) FILTER(WHERE total_us<8000000) AS under_eight_seconds,
                round((percentile_disc(0.50) WITHIN GROUP (ORDER BY total_us))/1000.0)::bigint
                    AS median_ms,
                round((percentile_disc(0.95) WITHIN GROUP (ORDER BY total_us))/1000.0)::bigint
                    AS p95_ms
            FROM latency GROUP BY GROUPING SETS ((), (response_class))
          ), calls AS (
            -- Settlement of a send follows acceptance, outside the customer-facing interval.
            SELECT a.job, sum(a.authorize_us) +
                  sum(a.settle_us) FILTER(WHERE a.kind='model') AS authorization_us,
                sum(a.external_us) FILTER(WHERE a.kind='model') AS model_us,
                sum(a.external_us) FILTER(WHERE a.kind='send') AS transport_us
            FROM whatsapp_attempts a JOIN latency l ON l.id=a.job
            GROUP BY a.job
            HAVING bool_and(a.authorize_us IS NOT NULL AND a.external_us IS NOT NULL
                AND a.settled_at IS NOT NULL AND
                (a.kind='send' OR a.settle_us IS NOT NULL))
                AND count(*) FILTER(WHERE a.kind='model') IN (2,3)
                AND count(*) FILTER(WHERE a.kind='send')=1
          ), complete AS (
            SELECT l.*, a.authorization_us, a.model_us, a.transport_us,
                total_us-queue_us-authorization_us-model_us-transport_us AS platform_us
            FROM latency l JOIN calls a ON l.id=a.job
            -- Regrouping can change the job on a peer's messages after an
            -- earlier inference. Its time is real, but not all queue time.
            WHERE NOT regrouped AND queue_us>=0
                AND queue_us+authorization_us+model_us+transport_us<=total_us
          ), timing AS (
            SELECT jsonb_build_object(
                'sample',count(*),
                'mean_ms',round(avg(total_us)/1000),
                'queue_ms',round(avg(queue_us)/1000),
                'authorization_ms',round(avg(authorization_us)/1000),
                'model_ms',round(avg(model_us)/1000),
                'transport_ms',round(avg(transport_us)/1000),
                'platform_ms',round(avg(platform_us)/1000)) AS parts
            FROM complete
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
            (SELECT parts FROM timing) AS timing,
            (SELECT coalesce(jsonb_object_agg(response_class, jsonb_build_object(
                'sample',sample, 'under_eight_seconds',under_eight_seconds,
                'median_ms',median_ms,'p95_ms',p95_ms)), '{}')
              FROM categories WHERE overall=0) AS by_class,
            sample, under_eight_seconds, median_ms, p95_ms
            FROM categories WHERE overall=1""").fetchone() | backlog(db)
