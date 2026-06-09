"""add telegram bindings (users.telegram_chat_id + telegram_pending_bindings)

Revision ID: j2k4l5m7n8p9
Revises: i0a1b2c3d4e5
Create Date: 2026-05-04 21:00:00.000000

"""

from alembic import op
import sqlalchemy as sa


revision = "j2k4l5m7n8p9"
down_revision = "i0a1b2c3d4e5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("telegram_chat_id", sa.String(), nullable=True),
    )

    op.create_table(
        "telegram_pending_bindings",
        sa.Column("id", sa.Uuid(), primary_key=True),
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
        sa.Column("created_by", sa.String(), nullable=True),
        sa.Column("updated_by", sa.String(), nullable=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("code", name="uq_telegram_pending_bindings_code"),
    )
    op.create_index(
        "ix_telegram_pending_bindings_user_id",
        "telegram_pending_bindings",
        ["user_id"],
    )
    op.create_index(
        "ix_telegram_pending_bindings_code",
        "telegram_pending_bindings",
        ["code"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_telegram_pending_bindings_code",
        table_name="telegram_pending_bindings",
    )
    op.drop_index(
        "ix_telegram_pending_bindings_user_id",
        table_name="telegram_pending_bindings",
    )
    op.drop_table("telegram_pending_bindings")
    op.drop_column("users", "telegram_chat_id")
