"""f02_03b_agent_credentials

Revision ID: a3f7c2d8e1b6
Revises: 68038b50e59f
Create Date: 2026-05-29 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'a3f7c2d8e1b6'
down_revision: Union[str, Sequence[str], None] = '68038b50e59f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agent_credentials",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("prefix", sa.String(length=16), nullable=False),
        sa.Column("hashed_key", sa.String(), nullable=False),
        sa.Column("created_by", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by", sa.String(), nullable=True),
    )
    op.create_unique_constraint(
        "uq_agent_credentials_prefix", "agent_credentials", ["prefix"]
    )
    op.create_index(
        "ix_agent_credentials_prefix", "agent_credentials", ["prefix"]
    )


def downgrade() -> None:
    op.drop_index("ix_agent_credentials_prefix", table_name="agent_credentials")
    op.drop_constraint(
        "uq_agent_credentials_prefix", "agent_credentials", type_="unique"
    )
    op.drop_table("agent_credentials")
