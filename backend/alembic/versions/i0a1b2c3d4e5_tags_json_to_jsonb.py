"""convert tags columns from json to jsonb

The references, lab_files, and journal_entries tables store their
``tags`` column as ``JSON``. The list endpoints filter entries that
contain a given tag with ``tags @> '["foo"]'``, but the ``@>``
containment operator only exists for ``JSONB``. The query fails at
runtime with::

    UndefinedFunctionError: operator does not exist: json @> json

Switching the column type to ``JSONB`` fixes the operator lookup.
Postgres can cast ``json -> jsonb`` automatically since the JSON we
store is just an array of strings.

Revision ID: i0a1b2c3d4e5
Revises: h9k3l5m7n8p9
Create Date: 2026-05-04 18:00:00.000000

"""

from alembic import op


revision = "i0a1b2c3d4e5"
down_revision = "h9k3l5m7n8p9"
branch_labels = None
depends_on = None


_TARGETS = [
    ("references", "tags"),
    ("lab_files", "tags"),
    ("journal_entries", "tags"),
]


def upgrade() -> None:
    for table, column in _TARGETS:
        op.execute(
            f'ALTER TABLE "{table}" '
            f'ALTER COLUMN {column} TYPE JSONB '
            f"USING {column}::jsonb"
        )


def downgrade() -> None:
    for table, column in _TARGETS:
        op.execute(
            f'ALTER TABLE "{table}" '
            f'ALTER COLUMN {column} TYPE JSON '
            f"USING {column}::json"
        )
