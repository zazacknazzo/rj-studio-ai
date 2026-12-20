"""Permit only exact, evidence-backed reconciliation of an ambiguous YCloud send."""

from alembic import op

revision = "0027_ycloud_reconciliation"
down_revision = "0026_human_message_context"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""CREATE TRIGGER ycloud_submitted_identity_immutable
        BEFORE UPDATE ON outbound_deliveries WHEN OLD.provider='ycloud'
        AND OLD.first_submission_at IS NOT NULL AND (
            NEW.submission_key IS NOT OLD.submission_key
            OR NEW.payload_fingerprint IS NOT OLD.payload_fingerprint
            OR NEW.first_submission_at IS NOT OLD.first_submission_at
            OR NEW.submission_started_at IS NOT OLD.submission_started_at
        ) BEGIN SELECT RAISE(ABORT,'YCloud submitted identity is immutable'); END
    """)
    op.execute("""CREATE TRIGGER ycloud_submitted_body_immutable
        BEFORE UPDATE OF body,recipient_address ON messages
        WHEN (NEW.body IS NOT OLD.body OR NEW.recipient_address IS NOT OLD.recipient_address)
        AND EXISTS (SELECT 1 FROM outbound_deliveries d WHERE d.provider='ycloud'
            AND d.outbound_message_id=OLD.id AND d.first_submission_at IS NOT NULL)
        BEGIN SELECT RAISE(ABORT,'YCloud submitted body is immutable'); END
    """)
    op.execute("""CREATE TABLE ycloud_reconciliation_evidence (
        delivery_id INTEGER PRIMARY KEY NOT NULL,
        submission_key TEXT NOT NULL UNIQUE,
        provider_message_id TEXT NOT NULL UNIQUE,
        request_digest TEXT NOT NULL CHECK(length(request_digest)=64),
        evidence_digest TEXT NOT NULL CHECK(length(evidence_digest)=64),
        control_revision INTEGER NOT NULL CHECK(control_revision>0),
        observed_at TEXT NOT NULL
    )""")
    op.execute("""CREATE TRIGGER ycloud_reconciliation_requires_submission
        BEFORE INSERT ON ycloud_reconciliation_evidence WHEN NOT EXISTS (
            SELECT 1 FROM outbound_deliveries d WHERE d.id=NEW.delivery_id
            AND d.provider='ycloud' AND d.state='unknown' AND d.status_conflict=0
            AND d.first_submission_at IS NOT NULL AND d.submission_started_at IS NOT NULL
            AND d.payload_fingerprint=NEW.request_digest AND d.attempt_count=1
            AND d.submission_key=NEW.submission_key
        ) BEGIN SELECT RAISE(ABORT,'YCloud reconciliation requires original submission'); END
    """)
    for action in ("UPDATE", "DELETE"):
        op.execute(f"""CREATE TRIGGER ycloud_reconciliation_evidence_no_{action.lower()}
            BEFORE {action} ON ycloud_reconciliation_evidence
            BEGIN SELECT RAISE(ABORT,'YCloud reconciliation evidence is immutable'); END
        """)
    delivery = """OLD.provider='ycloud' AND OLD.state='unknown' AND NEW.state='accepted'
        AND (OLD.provider_message_id IS NULL OR OLD.provider_message_id=NEW.provider_message_id)
        AND EXISTS (SELECT 1 FROM ycloud_reconciliation_evidence e
            WHERE e.delivery_id=OLD.id AND e.provider_message_id=NEW.provider_message_id
            AND e.request_digest=OLD.payload_fingerprint AND e.submission_key=OLD.submission_key)"""
    attempt = """OLD.outcome='unknown' AND NEW.outcome='accepted'
        AND EXISTS (SELECT 1 FROM ycloud_reconciliation_evidence e
            JOIN outbound_deliveries d ON d.id=e.delivery_id
            WHERE e.delivery_id=OLD.outbound_delivery_id AND d.provider='ycloud'
            AND d.first_submission_at IS NOT NULL AND d.payload_fingerprint=e.request_digest
            AND d.submission_key=e.submission_key AND e.provider_message_id=NEW.provider_message_id
            AND d.attempt_count=OLD.attempt_number)"""
    for name, proof in (
        ("outbound_delivery_state_transition", delivery),
        ("delivery_attempt_finalization_requires_current_claim", attempt),
        ("terminal_delivery_attempt_is_immutable", attempt),
    ):
        old = (
            op.get_bind()
            .exec_driver_sql(
                "SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?", (name,)
            )
            .scalar_one()
        )
        if "WHEN " not in old:
            raise RuntimeError("Expected canonical trigger missing")
        op.execute("DROP TRIGGER " + name)
        op.execute(old.replace("WHEN ", "WHEN NOT (" + proof + ") AND ", 1))


def downgrade():
    raise RuntimeError("Reconciliation evidence requires explicitly verified backup/restore")
