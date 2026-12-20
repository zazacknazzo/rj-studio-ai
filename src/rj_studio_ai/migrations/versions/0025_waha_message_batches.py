"""Persist original WAHA fragment membership without rewriting Messages."""

import sqlalchemy as sa
from alembic import op

revision = "0025_waha_message_batches"
down_revision = "0024_waha_reconciliation"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "waha_message_batches",
        sa.Column(
            "leader_id",
            sa.Integer(),
            sa.ForeignKey("messages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "member_id",
            sa.Integer(),
            sa.ForeignKey("messages.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.UniqueConstraint("leader_id", "position"),
    )
    op.create_table(
        "waha_manual_echoes",
        sa.Column("provider_message_id", sa.Text(), primary_key=True),
        sa.Column("opaque_id", sa.Text(), nullable=False),
        sa.Column("revision", sa.Text(), nullable=False),
    )


def downgrade():
    raise RuntimeError("Message batch evidence requires explicit verified backup/restore")
