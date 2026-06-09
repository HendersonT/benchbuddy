"""add sms messages

Revision ID: h9k3l5m7n8p9
Revises: g8j2k4l5m6n7
Create Date: 2026-03-25 12:00:00.000000

"""

from alembic import op
import sqlalchemy as sa

revision = "h9k3l5m7n8p9"
down_revision = "g8j2k4l5m6n7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sms_messages",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("created_by", sa.String, nullable=True),
        sa.Column("updated_by", sa.String, nullable=True),
        sa.Column("from_number", sa.String, nullable=False),
        sa.Column("to_number", sa.String, nullable=False),
        sa.Column("body", sa.Text, nullable=False, server_default=""),
        sa.Column("telnyx_message_id", sa.String, nullable=False, server_default=""),
        sa.Column("direction", sa.String, nullable=False, server_default="inbound"),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("processed", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processing_result", sa.Text, nullable=True, server_default=""),
    )
    op.create_index("ix_sms_messages_from_number", "sms_messages", ["from_number"])
    op.create_index("ix_sms_messages_received_at", "sms_messages", ["received_at"])
    op.create_index("ix_sms_messages_processed", "sms_messages", ["processed"])


def downgrade() -> None:
    op.drop_index("ix_sms_messages_processed", table_name="sms_messages")
    op.drop_index("ix_sms_messages_received_at", table_name="sms_messages")
    op.drop_index("ix_sms_messages_from_number", table_name="sms_messages")
    op.drop_table("sms_messages")
