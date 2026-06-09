"""phase4_onboarding_ordering

Revision ID: f1dfc4eee0c0
Revises: a3f1b9c7d8e2
Create Date: 2026-03-09 22:00:00.000000

"""
from __future__ import annotations
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'f1dfc4eee0c0'
down_revision: Union[str, Sequence[str], None] = 'a3f1b9c7d8e2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Tables already exist in production — created by previous deployment."""
    # onboarding_checklists, checklist_items, onboarding_assignments,
    # assignment_progress, order_requests, order_comments
    pass


def downgrade() -> None:
    pass
