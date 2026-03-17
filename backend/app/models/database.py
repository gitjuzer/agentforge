import enum
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class TaskStatus(str, enum.Enum):
    BACKLOG = "backlog"
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    REVIEW = "review"
    DONE = "done"


class SprintStatus(str, enum.Enum):
    PLANNING = "planning"
    ACTIVE = "active"
    REVIEW = "review"
    COMPLETED = "completed"


class MemoryType(str, enum.Enum):
    SHORT_TERM = "short_term"
    LONG_TERM = "long_term"
    EPISODIC = "episodic"
    SEMANTIC = "semantic"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(Uuid, primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[TaskStatus] = mapped_column(default=TaskStatus.BACKLOG, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    story_points: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sprint_id: Mapped[Optional[str]] = mapped_column(Uuid, ForeignKey("sprints.id"), nullable=True)
    parent_id: Mapped[Optional[str]] = mapped_column(Uuid, ForeignKey("tasks.id"), nullable=True)
    assignee: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    model_used: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    brainstorm_idea_id: Mapped[Optional[str]] = mapped_column(Uuid, ForeignKey("brainstorm_ideas.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    sprint: Mapped[Optional["Sprint"]] = relationship(back_populates="tasks")
    subtasks: Mapped[list["Task"]] = relationship(back_populates="parent", remote_side="Task.parent_id")
    parent: Mapped[Optional["Task"]] = relationship(back_populates="subtasks", remote_side="Task.id")
    execution_logs: Mapped[list["ExecutionLog"]] = relationship(back_populates="task")


class Sprint(Base):
    __tablename__ = "sprints"

    id: Mapped[str] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    goal: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[SprintStatus] = mapped_column(default=SprintStatus.PLANNING, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    tasks: Mapped[list["Task"]] = relationship(back_populates="sprint")


class ModelProfile(Base):
    __tablename__ = "model_profiles"

    id: Mapped[str] = mapped_column(Uuid, primary_key=True, default=uuid4)
    model_name: Mapped[str] = mapped_column(String(50), nullable=False)  # opus/sonnet/haiku
    task_type: Mapped[str] = mapped_column(String(100), nullable=False)
    success_rate: Mapped[float] = mapped_column(Float, default=0.0)
    avg_latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    avg_cost: Mapped[float] = mapped_column(Float, default=0.0)
    total_tasks: Mapped[int] = mapped_column(Integer, default=0)
    last_calibrated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SkillScore(Base):
    __tablename__ = "skill_scores"

    id: Mapped[str] = mapped_column(Uuid, primary_key=True, default=uuid4)
    model_name: Mapped[str] = mapped_column(String(50), nullable=False)
    skill_name: Mapped[str] = mapped_column(String(100), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)  # 0-100
    confidence: Mapped[float] = mapped_column(Float, default=0.0)  # 0-1
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class MemoryEntry(Base):
    __tablename__ = "memory_entries"

    id: Mapped[str] = mapped_column(Uuid, primary_key=True, default=uuid4)
    memory_type: Mapped[MemoryType] = mapped_column(nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    relevance_score: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    accessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    access_count: Mapped[int] = mapped_column(Integer, default=0)


class ExecutionLog(Base):
    __tablename__ = "execution_logs"

    id: Mapped[str] = mapped_column(Uuid, primary_key=True, default=uuid4)
    task_id: Mapped[Optional[str]] = mapped_column(Uuid, ForeignKey("tasks.id"), nullable=True)
    model_used: Mapped[str] = mapped_column(String(50), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost: Mapped[float] = mapped_column(Float, default=0.0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    task: Mapped[Optional["Task"]] = relationship(back_populates="execution_logs")

# Register User model so Base.metadata includes the users table
from app.models.user import User, UserRole  # noqa: F401
# Register Brainstorm models
from app.models.brainstorm import BrainstormSession, BrainstormIdea, SessionPhase, IdeaSource  # noqa: F401
# Register Chat model
from app.models.chat import ChatMessage as ChatMessageModel  # noqa: F401
# Register Agent heartbeat model
from app.models.agent_heartbeat import AgentHeartbeat  # noqa: F401
# Register Observation model
from app.models.observation import AgentObservation  # noqa: F401
# Register AppSettings model
from app.models.settings import AppSettings  # noqa: F401
# Register AgentPersona model
from app.models.personas import AgentPersona, PersonaRole  # noqa: F401
