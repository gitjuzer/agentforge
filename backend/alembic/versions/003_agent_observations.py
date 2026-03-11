"""Add agent_observations table.

Revision ID: 003_observations
Revises: 002_catchup
Create Date: 2026-03-11
"""
from alembic import op
import sqlalchemy as sa

revision = '003_observations'
down_revision = '002_catchup'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'agent_observations',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('agent_id', sa.String(50), nullable=False),
        sa.Column('agent_model', sa.String(50), nullable=False),
        sa.Column('observation_type', sa.String(30), nullable=False),
        sa.Column('topic', sa.String(100), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False, server_default=sa.text('0.5')),
        sa.Column('task_id', sa.Uuid(), nullable=True),
        sa.Column('metadata_json', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['task_id'], ['tasks.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_agent_observations_topic', 'agent_observations', ['topic'])
    op.create_index('ix_agent_observations_created_at', 'agent_observations', ['created_at'])
    op.create_index('ix_agent_observations_agent_model', 'agent_observations', ['agent_model'])


def downgrade() -> None:
    op.drop_index('ix_agent_observations_agent_model', table_name='agent_observations')
    op.drop_index('ix_agent_observations_created_at', table_name='agent_observations')
    op.drop_index('ix_agent_observations_topic', table_name='agent_observations')
    op.drop_table('agent_observations')
