"""
Agent status API router.

Provides:
  - GET  /api/agents/            List all agents with live/offline status
  - POST /api/agents/heartbeat   Agent sends heartbeat (upsert)
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.ws_manager import manager
from app.models.agent_heartbeat import AgentHeartbeat

logger = logging.getLogger(__name__)

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]

OFFLINE_THRESHOLD_SECONDS = 30  # Agent considered offline if no heartbeat for 30s


class HeartbeatRequest(BaseModel):
    agent_id: str
    name: str
    model: str = "opus"
    status: str = Field(default="idle", pattern="^(idle|active|offline)$")
    last_action: Optional[str] = None


def _serialize_agent(agent: AgentHeartbeat, now: datetime) -> dict:
    if agent.last_heartbeat:
        hb = agent.last_heartbeat if agent.last_heartbeat.tzinfo else agent.last_heartbeat.replace(tzinfo=timezone.utc)
        seconds_since = (now - hb).total_seconds()
    else:
        seconds_since = 9999
    is_live = seconds_since < OFFLINE_THRESHOLD_SECONDS
    return {
        "id": agent.id,
        "name": agent.name,
        "model": agent.model,
        "status": agent.status if is_live else "offline",
        "isLive": is_live,
        "lastAction": agent.last_action,
        "lastHeartbeat": agent.last_heartbeat.isoformat() if agent.last_heartbeat else None,
        "startedAt": agent.started_at.isoformat() if agent.started_at else None,
        "secondsSinceHeartbeat": round(seconds_since),
    }


@router.get("/")
async def list_agents(db: DBSession) -> dict:
    """Return all registered agents with their live/offline status."""
    now = datetime.now(timezone.utc)
    stmt = select(AgentHeartbeat).order_by(AgentHeartbeat.started_at.desc())
    result = await db.execute(stmt)
    agents = result.scalars().all()
    return {"items": [_serialize_agent(a, now) for a in agents]}


@router.post("/heartbeat", status_code=status.HTTP_200_OK)
async def heartbeat(payload: HeartbeatRequest, db: DBSession) -> dict:
    """Upsert agent heartbeat. Agents call this every few seconds."""
    now = datetime.now(timezone.utc)

    stmt = select(AgentHeartbeat).where(AgentHeartbeat.id == payload.agent_id)
    result = await db.execute(stmt)
    agent = result.scalar_one_or_none()

    if agent:
        agent.status = payload.status
        agent.last_action = payload.last_action
        agent.last_heartbeat = now
        agent.name = payload.name
        agent.model = payload.model
    else:
        agent = AgentHeartbeat(
            id=payload.agent_id,
            name=payload.name,
            model=payload.model,
            status=payload.status,
            last_action=payload.last_action,
            last_heartbeat=now,
            started_at=now,
        )
        db.add(agent)

    await db.commit()
    await db.refresh(agent)

    # Broadcast agent status update via WebSocket
    await manager.broadcast(json.dumps({
        "type": "agent_status",
        "payload": _serialize_agent(agent, now),
        "timestamp": now.isoformat(),
    }))

    return _serialize_agent(agent, now)


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_agent(agent_id: str, db: DBSession) -> None:
    """Remove an agent registration."""
    stmt = delete(AgentHeartbeat).where(AgentHeartbeat.id == agent_id)
    await db.execute(stmt)
    await db.commit()
