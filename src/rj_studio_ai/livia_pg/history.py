"""Read the visible timeline from the same sealed company transaction."""

from datetime import datetime

from rj_studio_ai.domain import MessageRecord
from rj_studio_ai.persistence import PersistenceUnavailable, RecentContextHistory


def visible_history(store, *, inbound_message_id, maximum_age, maximum_messages, lock_timeout=None):
    with store._connect(lock_timeout) as db:
        current = db.execute(
            "SELECT conversation_id,created_at FROM messages WHERE id=? AND direction='inbound'",
            (inbound_message_id,),
        ).fetchone()
        if not current:
            raise PersistenceUnavailable("Current message unavailable")
        conversation, at = current
        cutoff = (datetime.fromisoformat(at) - maximum_age).isoformat()
        rows = db.execute(
            """
            WITH timeline AS (
              SELECT 'inbound' AS direction, min(m.created_at) AS stamp,
                     coalesce(b.leader_id,m.id) AS seq,
                     string_agg(coalesce(a.transcript,m.body), chr(10)
                                ORDER BY b.position,m.id) AS body,
                     CASE WHEN count(a.transcript)>0 THEN 'audio' END AS source
              FROM messages m
              LEFT JOIN waha_message_batches b ON b.member_id=m.id
              LEFT JOIN ycloud_audio_jobs a ON a.inbound_message_id=m.id
                                            AND a.state='transcribed'
              WHERE m.conversation_id=? AND m.direction='inbound' AND m.id<?
              GROUP BY coalesce(b.leader_id,m.id)
              UNION ALL
              SELECT 'outbound',m.created_at,m.id,m.body,NULL
              FROM messages m JOIN outbound_deliveries d ON d.outbound_message_id=m.id
              WHERE m.conversation_id=? AND m.direction='outbound' AND m.id<?
                AND d.state IN ('sent','delivered','read','accepted')
              UNION ALL
              SELECT 'outbound',h.received_at,h.id,h.body,'human'
              FROM human_message_context h
              WHERE h.conversation_id=? AND h.received_at<? AND h.occurred_at<=?
                AND NOT EXISTS (SELECT 1 FROM outbound_deliveries d
                                WHERE d.provider=h.provider AND d.provider_channel_id=h.channel_id
                                  AND d.provider_message_id=h.provider_message_id)
            )
            SELECT direction,stamp,body,source FROM timeline
            ORDER BY stamp DESC,seq DESC LIMIT ?
            """,
            (
                conversation,
                inbound_message_id,
                conversation,
                inbound_message_id,
                conversation,
                at,
                at,
                maximum_messages + 1,
            ),
        ).fetchall()
    selected = [
        MessageRecord(d, body, source=source, at=datetime.fromisoformat(stamp))
        for d, stamp, body, source in rows[:maximum_messages]
        if stamp >= cutoff
    ]
    return RecentContextHistory(tuple(reversed(selected)), len(rows) > len(selected))
