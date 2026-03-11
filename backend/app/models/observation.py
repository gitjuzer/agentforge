import enum
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ObservationType(str, enum.Enum):
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    SKILL_DETECTED = "skill_detected"
    PATTERN_FOUND = "pattern_found"
    ERROR_RECOVERED = "error_recovered"
    PERFORMANCE_METRIC = "performance_metric"


class AgentObservation(Base):
    __tablename__ = "agent_observations"

    id: Mapped[str] = mapped_column(Uuid, primary_key=True, default=uuid4)
    agent_id: Mapped[str] = mapped_column(String(50), nullable=False)
    agent_model: Mapped[str] = mapped_column(String(50), nullable=False)
    observation_type: Mapped[ObservationType] = mapped_column(nullable=False)
    topic: Mapped[str] = mapped_column(String(100), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    task_id: Mapped[Optional[str]] = mapped_column(Uuid, ForeignKey("tasks.id"), nullable=True)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
