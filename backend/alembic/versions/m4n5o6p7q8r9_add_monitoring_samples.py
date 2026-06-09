"""add monitoring samples

Revision ID: m4n5o6p7q8r9
Revises: k3l5m7n8p9q1
Create Date: 2026-05-12 02:00:00.000000

"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "m4n5o6p7q8r9"
down_revision = "k3l5m7n8p9q1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "system_samples",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("sampled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cpu_percent", sa.Float(), nullable=True),
        sa.Column("load_1", sa.Float(), nullable=True),
        sa.Column("mem_total_bytes", sa.BigInteger(), nullable=True),
        sa.Column("mem_used_bytes", sa.BigInteger(), nullable=True),
        sa.Column("mem_cached_bytes", sa.BigInteger(), nullable=True),
        sa.Column("swap_used_bytes", sa.BigInteger(), nullable=True),
        sa.Column("disk_total_bytes", sa.BigInteger(), nullable=True),
        sa.Column("disk_used_bytes", sa.BigInteger(), nullable=True),
        sa.Column(
            "storage_breakdown",
            JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.create_index(
        "ix_system_samples_sampled_at",
        "system_samples",
        ["sampled_at"],
    )

    op.create_table(
        "container_samples",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("sampled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("container_name", sa.String(), nullable=False),
        sa.Column("cpu_percent", sa.Float(), nullable=True),
        sa.Column("mem_used_bytes", sa.BigInteger(), nullable=True),
        sa.Column("mem_limit_bytes", sa.BigInteger(), nullable=True),
    )
    op.create_index(
        "ix_container_samples_at_name",
        "container_samples",
        ["sampled_at", "container_name"],
    )


def downgrade() -> None:
    op.drop_index("ix_container_samples_at_name", table_name="container_samples")
    op.drop_table("container_samples")
    op.drop_index("ix_system_samples_sampled_at", table_name="system_samples")
    op.drop_table("system_samples")
