"""One reviewed, unanswered WhatsApp turn can rejoin the ordinary processing queue."""

from datetime import UTC, datetime

from rj_studio_ai.ycloud_policy import logical_identity

from . import interpret, owner_session, pilot


def migrate(db):
    # Only on a new desk or under the paused, sealed prepare-v2 migration.
    # The immutable baseline schema also serves simulators and legacy channels.
    db.execute("""
        CREATE TABLE IF NOT EXISTS operator_returns (
            inbound bigint NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
            operation text PRIMARY KEY REFERENCES automation_operation_receipts(operation_id)
        );
        CREATE OR REPLACE FUNCTION fn_terminal_processing_state_is_immutable()
        RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
        BEGIN
            IF OLD.state NOT IN ('completed', 'suppressed') OR NEW.state = OLD.state THEN
                RETURN NEW;
            END IF;
            IF OLD.state = 'suppressed' AND NEW.state = 'retryable'
                AND OLD.inbound_message_id = NEW.inbound_message_id
                AND OLD.attempt_count = 0 AND NEW.attempt_count = 0
                AND EXISTS (
                    SELECT 1 FROM operator_returns x
                    JOIN automation_operation_receipts r ON r.operation_id=x.operation
                    JOIN messages m ON m.id=x.inbound AND m.conversation_id=r.conversation_id
                    JOIN conversation_automation_controls a ON a.conversation_id=m.conversation_id
                    JOIN automation_operation_receipts p ON p.conversation_id=m.conversation_id
                        AND p.expected_revision=r.expected_revision-1
                        AND p.operator_id=r.operator_id AND p.action='pause'
                    WHERE x.inbound=NEW.inbound_message_id AND r.action='resume'
                        AND m.direction='inbound' AND m.provider='ycloud'
                        AND a.channel_id=m.recipient_address AND a.paused=0
                        AND a.revision=r.expected_revision+1 AND NEW.automation_revision=a.revision
                        AND x.xmin=pg_current_xact_id()::xid AND r.xmin=x.xmin
                        AND NOT EXISTS (SELECT 1 FROM messages n
                            WHERE n.conversation_id=m.conversation_id AND n.id>m.id)
                        AND NOT EXISTS (SELECT 1 FROM human_message_context h
                            WHERE h.conversation_id=m.conversation_id
                              AND h.received_at>=m.created_at)
                        AND NOT EXISTS (SELECT 1 FROM conversation_handoffs h
                            WHERE h.conversation_id=m.conversation_id AND h.active=1)
                ) THEN
                RETURN NEW;
            END IF;
            RAISE EXCEPTION 'terminal processing state is immutable' USING ERRCODE = '23514';
        END;
        $$;
    """)


def candidate(store, db, data):
    """Use the signed timeline, never a browser-supplied message id or a draft."""
    from .desk import occurrence
    from .turn import required

    latest = data["latest"]
    j = store.journal
    if (
        not latest.startswith("m")
        or not getattr(store.pg, "desk", None)
        or not pilot.supervised(store.settings)
        or interpret.mode() != "contextual"
        or j.manual_only
        or not j.admission_after
        or (owner_session.personal(store.settings) and not owner_session.operator_replies(store))
        or not db.execute("SELECT to_regclass('public.operator_returns')").fetchone()[0]
    ):
        return None
    mid = int(latest[1:])
    row = db.execute(
        """
        SELECT m.provider_message_id,m.body,a.resumed_at,
          EXISTS (SELECT 1 FROM operator_returns x
                  JOIN automation_operation_receipts r ON r.operation_id=x.operation
                  WHERE x.inbound=m.id AND r.action='resume'
                  AND r.conversation_id=m.conversation_id AND r.created_at=a.resumed_at)
        FROM messages m JOIN conversation_operation_ids i USING(conversation_id)
        JOIN conversation_automation_controls a USING(conversation_id)
        JOIN message_processing p ON p.inbound_message_id=m.id
        WHERE i.opaque_id=? AND m.id=? AND m.provider='ycloud' AND m.direction='inbound'
          AND m.recipient_address=? AND m.recipient_address=a.channel_id AND a.paused=1
          AND p.state='suppressed' AND p.attempt_count=0
          AND NOT EXISTS (SELECT 1 FROM messages n WHERE n.conversation_id=m.conversation_id
                          AND n.id>m.id)
          AND NOT EXISTS (SELECT 1 FROM human_message_context h
                          WHERE h.conversation_id=m.conversation_id
                              AND h.received_at>=m.created_at)
          AND NOT EXISTS (SELECT 1 FROM human_pause_effects h
                          WHERE h.conversation_id=m.conversation_id AND h.applied_at>=m.created_at)
          AND NOT EXISTS (SELECT 1 FROM waha_message_batches b
                          WHERE b.member_id=m.id AND b.leader_id<>m.id)
          AND NOT EXISTS (SELECT 1 FROM ycloud_audio_jobs WHERE inbound_message_id=m.id)
          AND NOT EXISTS (SELECT 1 FROM livia_channel_traces WHERE inbound_id=m.id)
        """,
        (data["chat"]["id"], mid, store.settings.ycloud_phone),
    ).fetchone()
    if not row or not row[1].strip() or required(row[1]):
        return None
    stamp = occurrence(db, mid)
    if (
        not stamp
        or stamp <= j.admission_after
        # Taking the chat back before the worker claims the return cancels
        # that queue entry. A new reviewed return may still claim it once.
        or (row[2] and stamp <= datetime.fromisoformat(row[2]) and not row[3])
        or logical_identity(row[0]) in j.model_reservations
        or not owner_session.in_window(store, db, row[0])
    ):
        return None
    return mid


def queue(db, operation, inbound, revision):
    # Same transaction as the resume receipt. Do not mint another inbound,
    # rewind a real attempt or loosen the admission cutoff for late webhooks.
    db.execute("INSERT INTO operator_returns VALUES (?,?)", (inbound, operation))
    if (
        db.execute(
            "UPDATE message_processing SET state='retryable',automation_revision=?,updated_at=? "
            "WHERE inbound_message_id=? AND state='suppressed' AND attempt_count=0",
            (revision, datetime.now(UTC).isoformat(), inbound),
        ).rowcount
        != 1
    ):
        raise ValueError("review_required")
