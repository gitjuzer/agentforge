"""Initial schema migration.

Revision ID: 001_initial
Revises:
Create Date: 2026-03-03
"""
from alembic import op
import sqlalchemy as sa

revision = '001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create sprints table
    op.create_table(
        'sprints',
        sa.Column('id', sa.Uuid(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('goal', sa.Text(), nullable=True),
        sa.Column('start_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('end_date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.Enum('planning', 'active', 'review', 'completed', name='sprintstatus'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create tasks table
    op.create_table(
        'tasks',
        sa.Column('id', sa.Uuid(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.Enum('backlog', 'todo', 'in_progress', 'review', 'done', name='taskstatus'), nullable=False),
        sa.Column('priority', sa.Integer(), nullable=False),
        sa.Column('story_points', sa.Integer(), nullable=True),
        sa.Column('sprint_id', sa.Uuid(), nullable=True),
        sa.Column('parent_id', sa.Uuid(), nullable=True),
        sa.Column('assignee', sa.String(255), nullable=True),
        sa.Column('model_used', sa.String(50), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['sprint_id'], ['sprints.id']),
        sa.ForeignKeyConstraint(['parent_id'], ['tasks.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create model_profiles table
    op.create_table(
        'model_profiles',
        sa.Column('id', sa.Uuid(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column('model_name', sa.String(50), nullable=False),
        sa.Column('task_type', sa.String(100), nullable=False),
        sa.Column('success_rate', sa.Float(), default=0.0),
        sa.Column('avg_latency_ms', sa.Float(), default=0.0),
        sa.Column('avg_cost', sa.Float(), default=0.0),
        sa.Column('total_tasks', sa.Integer(), default=0),
        sa.Column('last_calibrated', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create skill_scores table
    op.create_table(
        'skill_scores',
        sa.Column('id', sa.Uuid(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column('model_name', sa.String(50), nullable=False),
        sa.Column('skill_name', sa.String(100), nullable=False),
        sa.Column('score', sa.Float(), nullable=False),
        sa.Column('confidence', sa.Float(), default=0.0),
        sa.Column('measured_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create memory_entries table
    op.create_table(
        'memory_entries',
        sa.Column('id', sa.Uuid(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column('memory_type', sa.Enum('short_term', 'long_term', 'episodic', 'semantic', name='memorytype'), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('embedding_id', sa.String(255), nullable=True),
        sa.Column('relevance_score', sa.Float(), default=0.0),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('accessed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('access_count', sa.Integer(), default=0),
        sa.PrimaryKeyConstraint('id'),
    )

    # Create execution_logs table
    op.create_table(
        'execution_logs',
        sa.Column('id', sa.Uuid(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column('task_id', sa.Uuid(), nullable=True),
        sa.Column('model_used', sa.String(50), nullable=False),
        sa.Column('prompt_tokens', sa.Integer(), default=0),
        sa.Column('completion_tokens', sa.Integer(), default=0),
        sa.Column('cost', sa.Float(), default=0.0),
        sa.Column('latency_ms', sa.Float(), default=0.0),
        sa.Column('success', sa.Boolean(), default=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['task_id'], ['tasks.id']),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('execution_logs')
    op.drop_table('memory_entries')
    op.drop_table('skill_scores')
    op.drop_table('model_profiles')
    op.drop_table('tasks')
    op.drop_table('sprints')
