"""f10_01_stock_transactions_experiment_fk

Revision ID: 55b8660c05cc
Revises: 37fc8197eec0
Create Date: 2026-05-20 18:09:51.746961

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '55b8660c05cc'
down_revision: Union[str, Sequence[str], None] = '37fc8197eec0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add FK constraint: stock_transactions.experiment_id → experiments.id ON DELETE SET NULL."""
    op.create_foreign_key(
        "fk_stock_transactions_experiment_id",
        "stock_transactions",
        "experiments",
        ["experiment_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    """Remove FK constraint on stock_transactions.experiment_id."""
    op.drop_constraint(
        "fk_stock_transactions_experiment_id",
        "stock_transactions",
        type_="foreignkey",
    )
