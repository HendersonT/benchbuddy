"""add_entity_links

Revision ID: 93ca0306cd19
Revises: j2k4l5m7n8p9
Create Date: 2026-05-06 18:51:44.241429

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '93ca0306cd19'
down_revision: Union[str, Sequence[str], None] = 'j2k4l5m7n8p9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'entity_links',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('source_type', sa.String(), nullable=False),
        sa.Column('source_id', sa.Uuid(), nullable=False),
        sa.Column('target_type', sa.String(), nullable=True),
        sa.Column('target_id', sa.Uuid(), nullable=True),
        sa.Column('target_text', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_entity_links_source', 'entity_links', ['source_type', 'source_id'], unique=False)
    op.create_index('ix_entity_links_target', 'entity_links', ['target_type', 'target_id'], unique=False)
    op.create_index('ix_entity_links_text', 'entity_links', [sa.literal_column('lower(target_text)')], unique=False)


def downgrade() -> None:
    op.drop_index('ix_entity_links_text', table_name='entity_links')
    op.drop_index('ix_entity_links_target', table_name='entity_links')
    op.drop_index('ix_entity_links_source', table_name='entity_links')
    op.drop_table('entity_links')
