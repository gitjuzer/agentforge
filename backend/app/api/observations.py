"""
Agent Observation Bus API router.

Provides endpoints for publishing and querying agent observations:
  - POST /         — publish a new observation, broadcast via WebSocket
  - GET /          — query observations with optional filters
  - GET /stats     — aggregated observation statistics
  - GET /topics    — list distinct observation topics
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Annotated, Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.ws_manager import manager
from app.models.observation import AgentObservation, ObservationType

logger = logging.getLogger(__name__)

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class ObservationCreate(BaseModel):
    agent_id: str = Field(..., max_length=50)
    agent_model: str = Field(..., max_length=50)
    observation_type: ObservationType
    topic: str = Field(..., max_length=100)
    content: str
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    task_id: Optional[UUID] = None
    metadata_json: Optional[str] = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _serialize(obs: AgentObservation) -> dict:
    """Convert an AgentObservation ORM instance to a JSON-safe dict."""
    return {
        "id": str(obs.id),
        "agent_id": obs.agent_id,
        "agent_model": obs.agent_model,
        "observation_type": obs.observation_type.value if hasattr(obs.observation_type, "value") else obs.observation_type,
        "topic": obs.topic,
        "content": obs.content,
        "confidence": obs.confidence,
        "task_id": str(obs.task_id) if obs.task_id else None,
        "metadata_json": obs.metadata_json,
        "created_at": obs.created_at.isoformat() if obs.created_at else None,
    }


# ---------------------------------------------------------------------------
# POST / — publish observation
# ---------------------------------------------------------------------------

@router.post("/", status_code=status.HTTP_201_CREATED, summary="Publish observation")
async def publish_observation(payload: ObservationCreate, db: DBSession) -> dict:
    """Publish a new agent observation and broadcast it via WebSocket."""
    obs = AgentObservation(
        id=uuid4(),
        agent_id=payload.agent_id,
        agent_model=payload.agent_model,
        observation_type=payload.observation_type,
        topic=payload.topic,
        content=payload.content,
        confidence=payload.confidence,
        task_id=str(payload.task_id) if payload.task_id else None,
        metadata_json=payload.metadata_json,
        created_at=datetime.now(timezone.utc),
    )
    db.add(obs)
    await db.commit()
    await db.refresh(obs)

    serialized = _serialize(obs)
    await manager.broadcast(json.dumps({
        "type": "observation",
        "action": "published",
        "observation": serialized,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return serialized


# ---------------------------------------------------------------------------
# GET / — query observations
# ---------------------------------------------------------------------------

@router.get("/", summary="Query observations")
async def list_observations(
    db: DBSession,
    topic: Optional[str] = Query(None, description="Filter by topic"),
    agent_model: Optional[str] = Query(None, description="Filter by agent model"),
    observation_type: Optional[ObservationType] = Query(None, description="Filter by observation type"),
    hours: Optional[int] = Query(None, ge=1, description="Only observations from last N hours"),
    limit: int = Query(50, ge=1, le=500, description="Max results to return"),
) -> list[dict]:
    """Return observations with optional filters."""
    stmt = select(AgentObservation)

    if topic:
        stmt = stmt.where(AgentObservation.topic == topic)
    if agent_model:
        stmt = stmt.where(AgentObservation.agent_model == agent_model)
    if observation_type:
        stmt = stmt.where(AgentObservation.observation_type == observation_type)
    if hours:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        stmt = stmt.where(AgentObservation.created_at >= cutoff)

    stmt = stmt.order_by(AgentObservation.created_at.desc()).limit(limit)

    result = await db.execute(stmt)
    observations = result.scalars().all()
    return [_serialize(obs) for obs in observations]


# ---------------------------------------------------------------------------
# GET /stats — aggregated stats
# ---------------------------------------------------------------------------

@router.get("/stats", summary="Observation statistics")
async def observation_stats(db: DBSession) -> dict:
    """Return aggregated observation statistics."""
    # Total count
    total_result = await db.execute(
        select(func.count()).select_from(AgentObservation)
    )
    total: int = total_result.scalar_one() or 0

    # By type
    type_result = await db.execute(
        select(AgentObservation.observation_type, func.count())
        .group_by(AgentObservation.observation_type)
    )
    by_type = {row[0].value if hasattr(row[0], "value") else row[0]: row[1] for row in type_result.all()}

    # By model
    model_result = await db.execute(
        select(AgentObservation.agent_model, func.count())
        .group_by(AgentObservation.agent_model)
    )
    by_model = {row[0]: row[1] for row in model_result.all()}

    # By topic
    topic_result = await db.execute(
        select(AgentObservation.topic, func.count())
        .group_by(AgentObservation.topic)
    )
    by_topic = {row[0]: row[1] for row in topic_result.all()}

    # Recent 10
    recent_result = await db.execute(
        select(AgentObservation)
        .order_by(AgentObservation.created_at.desc())
        .limit(10)
    )
    recent = [_serialize(obs) for obs in recent_result.scalars().all()]

    return {
        "total_observations": total,
        "by_type": by_type,
        "by_model": by_model,
        "by_topic": by_topic,
        "recent_observations": recent,
    }


# ---------------------------------------------------------------------------
# GET /topics — distinct topics
# ---------------------------------------------------------------------------

@router.get("/topics", summary="List observation topics")
async def list_topics(db: DBSession) -> list[str]:
    """Return a list of distinct observation topics."""
    result = await db.execute(
        select(AgentObservation.topic).distinct().order_by(AgentObservation.topic)
    )
    return [row[0] for row in result.all()]
