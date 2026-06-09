"""f15_04_drop_password_reset_tokens_sms_messages

Revision ID: ec5905ec4a69
Revises: 55b8660c05cc
Create Date: 2026-05-20 18:47:32.092694

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'ec5905ec4a69'
down_revision: Union[str, Sequence[str], None] = '55b8660c05cc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Drop password_reset_tokens and sms_messages tables (F-15-04).

    Both features were removed from scope in Phase 4:
    - password_reset_tokens: self-service email reset dropped (email integration removed)
    - sms_messages: SMS delivery channel dropped
    """
    op.drop_index(op.f('ix_password_reset_tokens_token'), table_name='password_reset_tokens')
    op.drop_table('password_reset_tokens')
    op.drop_index(op.f('ix_sms_messages_from_number'), table_name='sms_messages')
    op.drop_index(op.f('ix_sms_messages_processed'), table_name='sms_messages')
    op.drop_index(op.f('ix_sms_messages_received_at'), table_name='sms_messages')
    op.drop_table('sms_messages')


def downgrade() -> None:
    """Recreate password_reset_tokens and sms_messages tables."""
    op.create_table('sms_messages',
    sa.Column('id', sa.UUID(), autoincrement=False, nullable=False),
    sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), autoincrement=False, nullable=False),
    sa.Column('updated_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), autoincrement=False, nullable=False),
    sa.Column('created_by', sa.VARCHAR(), autoincrement=False, nullable=True),
    sa.Column('updated_by', sa.VARCHAR(), autoincrement=False, nullable=True),
    sa.Column('from_number', sa.VARCHAR(), autoincrement=False, nullable=False),
    sa.Column('to_number', sa.VARCHAR(), autoincrement=False, nullable=False),
    sa.Column('body', sa.TEXT(), server_default=sa.text("''::text"), autoincrement=False, nullable=False),
    sa.Column('telnyx_message_id', sa.VARCHAR(), server_default=sa.text("''::character varying"), autoincrement=False, nullable=False),
    sa.Column('direction', sa.VARCHAR(), server_default=sa.text("'inbound'::character varying"), autoincrement=False, nullable=False),
    sa.Column('received_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), autoincrement=False, nullable=False),
    sa.Column('processed', sa.BOOLEAN(), server_default=sa.text('false'), autoincrement=False, nullable=False),
    sa.Column('processed_at', postgresql.TIMESTAMP(timezone=True), autoincrement=False, nullable=True),
    sa.Column('processing_result', sa.TEXT(), server_default=sa.text("''::text"), autoincrement=False, nullable=True),
    sa.PrimaryKeyConstraint('id', name=op.f('sms_messages_pkey'))
    )
    op.create_index(op.f('ix_sms_messages_received_at'), 'sms_messages', ['received_at'], unique=False)
    op.create_index(op.f('ix_sms_messages_processed'), 'sms_messages', ['processed'], unique=False)
    op.create_index(op.f('ix_sms_messages_from_number'), 'sms_messages', ['from_number'], unique=False)
    op.create_table('password_reset_tokens',
    sa.Column('id', sa.UUID(), autoincrement=False, nullable=False),
    sa.Column('user_id', sa.UUID(), autoincrement=False, nullable=False),
    sa.Column('token', sa.VARCHAR(), autoincrement=False, nullable=False),
    sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), autoincrement=False, nullable=False),
    sa.Column('expires_at', postgresql.TIMESTAMP(timezone=True), autoincrement=False, nullable=False),
    sa.Column('used', sa.BOOLEAN(), server_default=sa.text('false'), autoincrement=False, nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('password_reset_tokens_user_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('password_reset_tokens_pkey'))
    )
    op.create_index(op.f('ix_password_reset_tokens_token'), 'password_reset_tokens', ['token'], unique=True)
