"""Add lab_id and status columns to plasmids table.

Revision ID: e7a2b3c4d5f6
Revises: d5f3a7b2c1e4
Create Date: 2026-03-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "e7a2b3c4d5f6"
down_revision: Union[str, Sequence[str], None] = "d5f3a7b2c1e4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Already applied on VPS — columns exist.
    # Stub migration to restore alembic chain integrity.
    op.add_column("plasmids", sa.Column("lab_id", sa.String, nullable=True, server_default=""), schema=None)
    op.add_column("plasmids", sa.Column("status", sa.String, nullable=True, server_default="active"), schema=None)


def downgrade() -> None:
    op.drop_column("plasmids", "status")
    op.drop_column("plasmids", "lab_id")
