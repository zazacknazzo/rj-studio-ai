"""Private human text history, separate from operational journals and AI outbox."""

from alembic import op

revision = "0026_human_message_context"
down_revision = "0025_waha_message_batches"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""CREATE TABLE human_message_context (
        id INTEGER PRIMARY KEY,
        conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
        provider TEXT NOT NULL,
        provider_message_id TEXT NOT NULL,
        channel_id TEXT NOT NULL,
        body TEXT NOT NULL CHECK(length(body) BETWEEN 1 AND 16000),
        occurred_at TEXT NOT NULL,
        received_at TEXT NOT NULL,
        UNIQUE(provider,channel_id,provider_message_id)
    )""")
    op.execute(
        "CREATE INDEX human_context_conversation ON human_message_context"
        "(conversation_id,received_at)"
    )


def downgrade():
    raise RuntimeError("Human history requires explicitly verified backup/restore")
