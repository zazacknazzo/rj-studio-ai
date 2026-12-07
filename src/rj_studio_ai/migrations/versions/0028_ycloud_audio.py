"""Durable inbound media and separately labelled transcription, never a new identity."""

from alembic import op

revision = "0028_ycloud_audio"
down_revision = "0027_ycloud_reconciliation"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""CREATE TABLE ycloud_audio_jobs (
        inbound_message_id INTEGER PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
        media_url TEXT, mime_type TEXT NOT NULL, expected_sha256 TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN (
            'pending','claimed','submitted','transcribed','failed','unknown','suppressed')),
        owner_token TEXT, lease_expires_at TEXT, submission_started_at TEXT,
        transcript TEXT, safe_error_code TEXT, updated_at TEXT NOT NULL,
        CHECK ((state='transcribed' AND transcript IS NOT NULL) OR
               (state!='transcribed' AND transcript IS NULL))
    )""")
    op.execute("""CREATE TRIGGER ycloud_audio_terminal_immutable
        BEFORE UPDATE ON ycloud_audio_jobs
        WHEN OLD.state IN ('transcribed','failed','unknown','suppressed')
        BEGIN SELECT RAISE(ABORT,'Terminal audio job is immutable'); END""")
    op.execute("""CREATE TRIGGER ycloud_audio_submission_immutable
        BEFORE UPDATE ON ycloud_audio_jobs WHEN OLD.submission_started_at IS NOT NULL
        AND NEW.submission_started_at IS NOT OLD.submission_started_at
        BEGIN SELECT RAISE(ABORT,'Audio submission marker is immutable'); END""")


def downgrade():
    raise RuntimeError("Audio evidence requires reviewed backup/restore, never destructive downgrade")
