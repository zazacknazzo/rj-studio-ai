"""One installation and one UTC window. Never select text, addresses or IDs for export."""

from datetime import UTC, datetime, timedelta

# One statement observes one consistent snapshot, even during an active delivery.
# Attribute replies to the ingress window, bookings to their first recorded event.
SUMMARY = """
WITH period AS (SELECT %s::timestamptz AS a,%s::timestamptz AS b),
incoming AS (
 SELECT m.id,m.created_at::timestamptz AS arrived,m.conversation_id,
        p.state,b.leader_id
 FROM messages m CROSS JOIN period x
 LEFT JOIN message_processing p ON p.inbound_message_id=m.id
 LEFT JOIN waha_message_batches b ON b.member_id=m.id
 WHERE m.direction='inbound' AND m.created_at::timestamptz>=x.a AND m.created_at::timestamptz<x.b
), latest_suppressed AS (
 SELECT i.id, coalesce(a.paused,0)=1 OR coalesce(h.active,0)=1 AS paused,
        coalesce(a.resumed_at::timestamptz>=i.arrived,false)
         OR coalesce(h.released_at::timestamptz>=i.arrived,false) AS reviewed
 FROM incoming i LEFT JOIN conversation_automation_controls a USING(conversation_id)
 LEFT JOIN conversation_handoffs h USING(conversation_id)
 JOIN messages leader ON leader.id=coalesce(i.leader_id,i.id)
    AND leader.direction='inbound' AND leader.conversation_id=i.conversation_id
 JOIN message_processing turn ON turn.inbound_message_id=leader.id
 WHERE turn.state='suppressed' AND NOT EXISTS (
   SELECT FROM messages n WHERE n.conversation_id=i.conversation_id AND n.id>i.id
     AND n.direction='inbound'
 )
), deliveries AS (
 SELECT i.id,d.state,d.accepted_at IS NOT NULL AS ack,
  extract(epoch FROM d.accepted_at::timestamptz-i.arrived)*1000 AS total,
  extract(epoch FROM d.created_at::timestamptz-i.arrived)*1000 AS before_queue,
  extract(epoch FROM d.submission_started_at::timestamptz-d.created_at::timestamptz)*1000
    AS in_queue,
  extract(epoch FROM d.accepted_at::timestamptz-d.submission_started_at::timestamptz)*1000
    AS after_submit
 FROM incoming i JOIN messages o ON o.in_reply_to_message_id=i.id AND o.direction='outbound'
 JOIN outbound_deliveries d ON d.outbound_message_id=o.id
), traces AS (
 SELECT i.id,t.payload::jsonb->'stages' AS stages
 FROM incoming i JOIN livia_channel_traces t ON t.inbound_id=i.id
), stages AS (
 SELECT (s->>'attempted')::boolean AS attempted,(s->>'cost_microbrl')::bigint AS amount,
   (s->>'latency_ms')::int AS elapsed,(s->>'provider_ms')::int AS provider,
   EXISTS(SELECT FROM deliveries d WHERE d.id=t.id AND d.ack) AS answered
 FROM traces t CROSS JOIN LATERAL jsonb_array_elements(t.stages) s
), bookings AS (
 SELECT body->>'status' AS status,body->>'origin' AS source
 FROM agenda_records CROSS JOIN period x WHERE kind='visits'
   AND (body#>>'{history,-1,at}')::timestamptz>=x.a AND (body#>>'{history,-1,at}')::timestamptz<x.b
)
SELECT
 (SELECT jsonb_build_object(
    'inbound',count(*),'conversations',count(DISTINCT conversation_id),
    'suppressed',count(*) FILTER(WHERE state='suppressed'),
    'grouped_suppressed',count(*) FILTER(WHERE state='suppressed' AND leader_id<>id),
    'unclassified',count(*) FILTER(WHERE state IS NULL),
    'pending',count(*) FILTER(WHERE state IN ('processing','retryable')),
    'processed',count(*) FILTER(WHERE state='completed')
 ) FROM incoming)
 ||
 (SELECT jsonb_build_object(
    'last_suppressed_paused',count(*) FILTER(WHERE paused),
    'last_suppressed_released',count(*) FILTER(WHERE NOT paused AND reviewed),
    'last_suppressed_check',count(*) FILTER(WHERE NOT paused AND NOT reviewed)
 ) FROM latest_suppressed)
 ||
 (SELECT jsonb_build_object(
    'outbound',count(*),'accepted',count(*) FILTER(WHERE ack),
    'delivered_or_read',count(*) FILTER(WHERE state IN ('delivered','read')),
    'unknown_delivery',count(*) FILTER(WHERE state='unknown'),
    'failed',count(*) FILTER(WHERE state='failed'),
    'valid_times',count(*) FILTER(WHERE total>=0),'clock_errors',count(*) FILTER(WHERE total<0),
    'p50_ms',round(percentile_cont(.5) WITHIN GROUP (ORDER BY total) FILTER(WHERE total>=0)),
    'p95_ms',round(percentile_cont(.95) WITHIN GROUP (ORDER BY total) FILTER(WHERE total>=0)),
    'under_8s',count(*) FILTER(WHERE total>=0 AND total<8000),
    'mean_before_queue_ms',round(avg(before_queue) FILTER(WHERE ack AND before_queue>=0)),
    'mean_in_queue_ms',round(avg(in_queue) FILTER(WHERE ack AND in_queue>=0)),
    'mean_after_submission_ms',round(avg(after_submit) FILTER(WHERE ack AND after_submit>=0))
 ) FROM deliveries)
 ||
 (SELECT jsonb_build_object(
    'traced_turns',(SELECT count(*) FROM traces),
    'attempted_stages',count(*) FILTER(WHERE attempted),
    'unknown_cost_stages',count(*) FILTER(WHERE attempted AND amount IS NULL),
    'known_microbrl',coalesce(sum(amount) FILTER(WHERE attempted),0),
    'reply_microbrl',coalesce(sum(amount) FILTER(WHERE attempted AND answered),0),
    'stages_ms',sum(elapsed) FILTER(WHERE attempted),
    'provider_samples',count(provider) FILTER(WHERE attempted),
    'provider_ms',sum(provider) FILTER(WHERE attempted)
 ) FROM stages)
 ||
 (SELECT jsonb_build_object(
    'bookings',count(*),'cancelled',count(*) FILTER(WHERE status='cancelled'),
    'whatsapp_bookings',count(*) FILTER(WHERE source='WhatsApp'),
    'whatsapp_active',count(*) FILTER(WHERE source='WhatsApp'
                        AND status IN ('pending','booked','confirmed','active'))
 ) FROM bookings)
"""


def report(db, start: datetime, end: datetime) -> dict:
    """Read with a connection bound by the caller. No caller-supplied schema or DSN."""
    if any(
        not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None
        for value in (start, end)
    ):
        raise ValueError("Informe o fuso do período.")
    start, end = start.astimezone(UTC), end.astimezone(UTC)
    if not timedelta(0) < end - start <= timedelta(days=31):
        raise ValueError("Use um período positivo de até 31 dias.")
    (totals,) = db.execute(SUMMARY, (start, end)).fetchone()
    return dict(start=start.isoformat(), end=end.isoformat(), **totals)
