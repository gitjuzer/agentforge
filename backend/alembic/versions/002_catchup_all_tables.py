"""Catch-up migration: add all tables and columns created since initial.

Adds: users, brainstorm_sessions, brainstorm_ideas, chat_messages,
agent_heartbeats tables. Adds progress and brainstorm_idea_id columns
to tasks table.

Revision ID: 002_catchup
Revises: 001_initial
Create Date: 2026-03-11
"""
from alembic import op
import sqlalchemy as sa

revision = '002_catchup'
down_revision = '001_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Users table ──
    op.create_table(
        'users',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('email', sa.String(255), nullable=False),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('display_name', sa.String(255), nullable=False),
        sa.Column('nickname', sa.String(50), nullable=True),
        sa.Column('role', sa.String(9), nullable=False, server_default='developer'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
    )

    # ── Brainstorm sessions table ──
    op.create_table(
        'brainstorm_sessions',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('topic', sa.Text(), nullable=False),
        sa.Column('context', sa.Text(), nullable=True),
        sa.Column('phase', sa.String(10), nullable=False, server_default='frame'),
        sa.Column('size', sa.String(20), nullable=False, server_default='medium'),
        sa.Column('max_rounds', sa.Integer(), nullable=False, server_default=sa.text('3')),
        sa.Column('current_round', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('created_by', sa.String(255), nullable=True),
        sa.Column('method', sa.String(50), nullable=True, server_default='brainwriting'),
        sa.Column('critique_data', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    # ── Brainstorm ideas table ──
    op.create_table(
        'brainstorm_ideas',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('session_id', sa.Uuid(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('source', sa.String(6), nullable=False),
        sa.Column('author_id', sa.Uuid(), nullable=True),
        sa.Column('author_nickname', sa.String(50), nullable=True),
        sa.Column('round_number', sa.Integer(), nullable=False, server_default=sa.text('1')),
        sa.Column('votes', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('group_label', sa.String(100), nullable=True),
        sa.Column('is_combined', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('parent_idea_id', sa.Uuid(), nullable=True),
        sa.Column('idea_type', sa.String(20), nullable=True, server_default='new'),
        sa.Column('impact_score', sa.Float(), nullable=True),
        sa.Column('feasibility_score', sa.Float(), nullable=True),
        sa.Column('novelty_score', sa.Float(), nullable=True),
        sa.Column('score_count', sa.Integer(), nullable=True, server_default=sa.text('0')),
        sa.Column('critique_flag', sa.String(20), nullable=True),
        sa.Column('critique_reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['brainstorm_sessions.id']),
        sa.ForeignKeyConstraint(['parent_idea_id'], ['brainstorm_ideas.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    # ── Chat messages table ──
    op.create_table(
        'chat_messages',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('role', sa.String(10), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('model', sa.String(50), nullable=True),
        sa.Column('author_id', sa.Uuid(), nullable=True),
        sa.Column('author_nickname', sa.String(50), nullable=True),
        sa.Column('tokens_input', sa.Integer(), nullable=True, server_default=sa.text('0')),
        sa.Column('tokens_output', sa.Integer(), nullable=True, server_default=sa.text('0')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    # ── Agent heartbeats table ──
    op.create_table(
        'agent_heartbeats',
        sa.Column('id', sa.String(50), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('model', sa.String(50), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='idle'),
        sa.Column('last_action', sa.Text(), nullable=True),
        sa.Column('last_heartbeat', sa.DateTime(timezone=True), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    # ── Add columns to tasks table ──
    with op.batch_alter_table('tasks') as batch_op:
        batch_op.add_column(sa.Column('progress', sa.Integer(), nullable=True, server_default=sa.text('0')))
        batch_op.add_column(sa.Column('brainstorm_idea_id', sa.Uuid(), nullable=True))
        batch_op.create_foreign_key('fk_tasks_brainstorm_idea', 'brainstorm_ideas', ['brainstorm_idea_id'], ['id'])


def downgrade() -> None:
    with op.batch_alter_table('tasks') as batch_op:
        batch_op.drop_constraint('fk_tasks_brainstorm_idea', type_='foreignkey')
        batch_op.drop_column('brainstorm_idea_id')
        batch_op.drop_column('progress')

    op.drop_table('agent_heartbeats')
    op.drop_table('chat_messages')
    op.drop_table('brainstorm_ideas')
    op.drop_table('brainstorm_sessions')
    op.drop_table('users')
