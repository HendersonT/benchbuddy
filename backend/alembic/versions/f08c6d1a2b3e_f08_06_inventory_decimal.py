"""f08_06 inventory quantity/threshold float->numeric

Revision ID: f08c6d1a2b3e
Revises: a3f7c2d8e1b6
Create Date: 2026-05-29 00:00:00.000000

Migrates three inventory float columns to numeric(16,6):
  - parts.reorder_threshold
  - stock_items.quantity
  - stock_transactions.quantity

Notes / operator warning:
  - This is a TYPE change with an explicit USING cast. Postgres rewrites the
    table and holds an ACCESS EXCLUSIVE lock for the duration. stock_transactions
    is the append-only ledger and is the largest table — check its row count
    first (SELECT count(*) FROM stock_transactions;) and run this ONLY in a
    maintenance window.
  - Existing IEEE-754 float artifacts (e.g. 0.30000000000000004) are rounded to
    6 decimal places on the way in. This is a deliberate cleanup, not data loss
    for the quantities we actually store (sub-µL / sub-µg resolution).
  - Reversible: downgrade casts back to double precision.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f08c6d1a2b3e"
down_revision: Union[str, Sequence[str], None] = "a3f7c2d8e1b6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "parts",
        "reorder_threshold",
        type_=sa.Numeric(16, 6),
        existing_type=sa.Float(),
        existing_nullable=False,
        existing_server_default=sa.text("0"),
        postgresql_using="reorder_threshold::numeric(16,6)",
    )
    op.alter_column(
        "stock_items",
        "quantity",
        type_=sa.Numeric(16, 6),
        existing_type=sa.Float(),
        existing_nullable=False,
        existing_server_default=sa.text("0"),
        postgresql_using="quantity::numeric(16,6)",
    )
    op.alter_column(
        "stock_transactions",
        "quantity",
        type_=sa.Numeric(16, 6),
        existing_type=sa.Float(),
        existing_nullable=False,
        postgresql_using="quantity::numeric(16,6)",
    )


def downgrade() -> None:
    op.alter_column(
        "stock_transactions",
        "quantity",
        type_=sa.Float(),
        existing_type=sa.Numeric(16, 6),
        existing_nullable=False,
        postgresql_using="quantity::double precision",
    )
    op.alter_column(
        "stock_items",
        "quantity",
        type_=sa.Float(),
        existing_type=sa.Numeric(16, 6),
        existing_nullable=False,
        existing_server_default=sa.text("0"),
        postgresql_using="quantity::double precision",
    )
    op.alter_column(
        "parts",
        "reorder_threshold",
        type_=sa.Float(),
        existing_type=sa.Numeric(16, 6),
        existing_nullable=False,
        existing_server_default=sa.text("0"),
        postgresql_using="reorder_threshold::double precision",
    )
