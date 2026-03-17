"""Agent Persona model for swarm architecture."""

import enum
from datetime import datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.database import Base, _utcnow


class PersonaRole(str, enum.Enum):
    ROUTER = "router"
    FEATURE_DEVELOPER = "feature_developer"
    QA_TESTER = "qa_tester"
    SECURITY_AUDITOR = "security_auditor"
    DEVILS_ADVOCATE = "devils_advocate"
    SYNTHESIS = "synthesis"
    GENERAL = "general"


class AgentPersona(Base):
    __tablename__ = "agent_personas"

    id: Mapped[str] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    role: Mapped[PersonaRole] = mapped_column(default=PersonaRole.GENERAL, nullable=False)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    allowed_tools: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON encoded list or comma-separated
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
