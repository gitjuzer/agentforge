"""Brainstorming session and idea models."""

import enum
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SessionPhase(str, enum.Enum):
    FRAME = "frame"
    DIVERGE = "diverge"
    CLUSTER = "cluster"
    CRITIQUE = "critique"
    EVALUATE = "evaluate"
    SYNTHESIZE = "synthesize"
    DONE = "done"


class IdeaSource(str, enum.Enum):
    HUMAN = "human"
    OPUS = "opus"
    SONNET = "sonnet"
    HAIKU = "haiku"


class IdeaType(str, enum.Enum):
    NEW = "new"
    BUILD_ON = "build_on"
    GENERALIZE = "generalize"
    COMBINE = "combine"


class BrainstormSession(Base):
    __tablename__ = "brainstorm_sessions"

    id: Mapped[str] = mapped_column(Uuid, primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    topic: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    method: Mapped[str] = mapped_column(String(50), default="brainwriting", nullable=False)
    phase: Mapped[SessionPhase] = mapped_column(default=SessionPhase.FRAME, nullable=False)
    size: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    max_rounds: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    current_round: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    critique_data: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON: cluster-level critiques
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    ideas: Mapped[list["BrainstormIdea"]] = relationship(back_populates="session", cascade="all, delete-orphan")


class BrainstormIdea(Base):
    __tablename__ = "brainstorm_ideas"

    id: Mapped[str] = mapped_column(Uuid, primary_key=True, default=uuid4)
    session_id: Mapped[str] = mapped_column(Uuid, ForeignKey("brainstorm_sessions.id"), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[IdeaSource] = mapped_column(nullable=False)
    author_id: Mapped[Optional[str]] = mapped_column(Uuid, ForeignKey("users.id"), nullable=True)
    author_nickname: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    round_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    votes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # kept for backward compat
    group_label: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_combined: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    parent_idea_id: Mapped[Optional[str]] = mapped_column(Uuid, ForeignKey("brainstorm_ideas.id"), nullable=True)
    idea_type: Mapped[str] = mapped_column(String(20), default="new", nullable=False)
    impact_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    feasibility_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    novelty_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    score_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    critique_flag: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # kill, challenge, defend
    critique_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    session: Mapped["BrainstormSession"] = relationship(back_populates="ideas")
    parent: Mapped[Optional["BrainstormIdea"]] = relationship(remote_side="BrainstormIdea.id")
