"""phase2_experiments_protocols_operations_plasmids

Revision ID: 2eefe61058d7
Revises: c9e204e48a44
Create Date: 2026-03-08 02:03:36.305244

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2eefe61058d7'
down_revision: Union[str, Sequence[str], None] = 'c9e204e48a44'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema — Phase 2 tables only (Phase 1 tables already exist)."""
    # New standalone tables
    op.create_table('chores',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=True),
    sa.Column('updated_by', sa.String(), nullable=True),
    sa.Column('name', sa.String(), nullable=False),
    sa.Column('description', sa.Text(), server_default='', nullable=True),
    sa.Column('category', sa.String(), server_default='', nullable=False),
    sa.Column('frequency', sa.String(), server_default='', nullable=False),
    sa.Column('custom_interval_days', sa.Integer(), nullable=True),
    sa.Column('rotation', sa.JSON(), server_default='[]', nullable=True),
    sa.Column('current_assignee_index', sa.Integer(), server_default='0', nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('last_completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_completed_by', sa.String(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('experiments',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=True),
    sa.Column('updated_by', sa.String(), nullable=True),
    sa.Column('title', sa.String(), nullable=False),
    sa.Column('date', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('experimenter', sa.String(), server_default='', nullable=False),
    sa.Column('protocol_version_id', sa.Uuid(), nullable=True),
    sa.Column('project_id', sa.Uuid(), nullable=True),
    sa.Column('status', sa.String(), server_default='in_progress', nullable=False),
    sa.Column('notes', sa.Text(), server_default='', nullable=True),
    sa.Column('tags', sa.JSON(), server_default='[]', nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('protocols',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=True),
    sa.Column('updated_by', sa.String(), nullable=True),
    sa.Column('name', sa.String(), nullable=False),
    sa.Column('description', sa.Text(), server_default='', nullable=True),
    sa.Column('category', sa.String(), server_default='general', nullable=False),
    sa.Column('author', sa.String(), server_default='', nullable=False),
    sa.Column('is_archived', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('current_version', sa.Integer(), server_default='0', nullable=False),
    sa.PrimaryKeyConstraint('id')
    )

    # Tables with FK to new standalone tables or existing Phase 1 tables
    op.create_table('chore_completions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=True),
    sa.Column('updated_by', sa.String(), nullable=True),
    sa.Column('chore_id', sa.Uuid(), nullable=False),
    sa.Column('completed_by', sa.String(), server_default='', nullable=False),
    sa.Column('completed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('notes', sa.Text(), server_default='', nullable=True),
    sa.ForeignKeyConstraint(['chore_id'], ['chores.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('equipment',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=True),
    sa.Column('updated_by', sa.String(), nullable=True),
    sa.Column('name', sa.String(), nullable=False),
    sa.Column('model', sa.String(), server_default='', nullable=False),
    sa.Column('serial_number', sa.String(), nullable=True),
    sa.Column('manufacturer', sa.String(), server_default='', nullable=False),
    sa.Column('location_id', sa.Uuid(), nullable=True),
    sa.Column('status', sa.String(), server_default='operational', nullable=False),
    sa.Column('purchase_date', sa.DateTime(timezone=True), nullable=True),
    sa.Column('warranty_expiry', sa.DateTime(timezone=True), nullable=True),
    sa.Column('certification_expiry', sa.DateTime(timezone=True), nullable=True),
    sa.Column('notes', sa.Text(), server_default='', nullable=True),
    sa.Column('is_archived', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.ForeignKeyConstraint(['location_id'], ['locations.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('experiment_results',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=True),
    sa.Column('updated_by', sa.String(), nullable=True),
    sa.Column('experiment_id', sa.Uuid(), nullable=False),
    sa.Column('result_type', sa.String(), server_default='', nullable=False),
    sa.Column('title', sa.String(), server_default='', nullable=False),
    sa.Column('description', sa.Text(), server_default='', nullable=True),
    sa.Column('file_path', sa.String(), nullable=True),
    sa.Column('data', sa.JSON(), nullable=True),
    sa.ForeignKeyConstraint(['experiment_id'], ['experiments.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('plasmids',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=True),
    sa.Column('updated_by', sa.String(), nullable=True),
    sa.Column('name', sa.String(), nullable=False),
    sa.Column('description', sa.Text(), server_default='', nullable=True),
    sa.Column('backbone', sa.String(), server_default='', nullable=True),
    sa.Column('resistance', sa.String(), server_default='', nullable=True),
    sa.Column('insert_description', sa.Text(), server_default='', nullable=True),
    sa.Column('creator', sa.String(), server_default='', nullable=True),
    sa.Column('size_bp', sa.Integer(), nullable=True),
    sa.Column('genbank_filename', sa.String(), nullable=True),
    sa.Column('location_id', sa.Uuid(), nullable=True),
    sa.Column('is_archived', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('tags', sa.JSON(), server_default='[]', nullable=True),
    sa.ForeignKeyConstraint(['location_id'], ['locations.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('protocol_versions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=True),
    sa.Column('updated_by', sa.String(), nullable=True),
    sa.Column('protocol_id', sa.Uuid(), nullable=False),
    sa.Column('version', sa.Integer(), server_default='1', nullable=False),
    sa.Column('changelog', sa.Text(), server_default='', nullable=True),
    sa.ForeignKeyConstraint(['protocol_id'], ['protocols.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )

    # Second-level FK tables
    op.create_table('maintenance_logs',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=True),
    sa.Column('updated_by', sa.String(), nullable=True),
    sa.Column('equipment_id', sa.Uuid(), nullable=False),
    sa.Column('maintenance_type', sa.String(), server_default='', nullable=False),
    sa.Column('description', sa.Text(), server_default='', nullable=True),
    sa.Column('performed_by', sa.String(), server_default='', nullable=False),
    sa.Column('performed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('next_due', sa.DateTime(timezone=True), nullable=True),
    sa.Column('cost', sa.Float(), nullable=True),
    sa.Column('notes', sa.Text(), server_default='', nullable=True),
    sa.ForeignKeyConstraint(['equipment_id'], ['equipment.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('primers',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=True),
    sa.Column('updated_by', sa.String(), nullable=True),
    sa.Column('name', sa.String(), nullable=False),
    sa.Column('sequence', sa.Text(), server_default='', nullable=False),
    sa.Column('description', sa.Text(), server_default='', nullable=True),
    sa.Column('melting_temp', sa.Float(), nullable=True),
    sa.Column('plasmid_id', sa.Uuid(), nullable=True),
    sa.Column('direction', sa.String(), nullable=True),
    sa.Column('purpose', sa.String(), server_default='', nullable=True),
    sa.ForeignKeyConstraint(['plasmid_id'], ['plasmids.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('protocol_steps',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=True),
    sa.Column('updated_by', sa.String(), nullable=True),
    sa.Column('protocol_version_id', sa.Uuid(), nullable=False),
    sa.Column('step_order', sa.Integer(), server_default='0', nullable=False),
    sa.Column('title', sa.String(), server_default='', nullable=False),
    sa.Column('description', sa.Text(), server_default='', nullable=True),
    sa.Column('duration_minutes', sa.Integer(), nullable=True),
    sa.Column('warnings', sa.Text(), server_default='', nullable=True),
    sa.Column('expected_materials', sa.JSON(), server_default='[]', nullable=True),
    sa.Column('expected_equipment', sa.JSON(), server_default='[]', nullable=True),
    sa.ForeignKeyConstraint(['protocol_version_id'], ['protocol_versions.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('experiment_materials',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=True),
    sa.Column('updated_by', sa.String(), nullable=True),
    sa.Column('experiment_id', sa.Uuid(), nullable=False),
    sa.Column('part_id', sa.Uuid(), nullable=False),
    sa.Column('stock_item_id', sa.Uuid(), nullable=True),
    sa.Column('planned_quantity', sa.Float(), server_default='0', nullable=False),
    sa.Column('actual_quantity', sa.Float(), server_default='0', nullable=False),
    sa.Column('unit', sa.String(), server_default='each', nullable=False),
    sa.Column('lot_number', sa.String(), nullable=True),
    sa.Column('notes', sa.Text(), server_default='', nullable=True),
    sa.ForeignKeyConstraint(['experiment_id'], ['experiments.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['part_id'], ['parts.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['stock_item_id'], ['stock_items.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    """Downgrade schema — drop only Phase 2 tables."""
    op.drop_table('experiment_materials')
    op.drop_table('protocol_steps')
    op.drop_table('primers')
    op.drop_table('maintenance_logs')
    op.drop_table('protocol_versions')
    op.drop_table('plasmids')
    op.drop_table('experiment_results')
    op.drop_table('equipment')
    op.drop_table('chore_completions')
    op.drop_table('protocols')
    op.drop_table('experiments')
    op.drop_table('chores')
