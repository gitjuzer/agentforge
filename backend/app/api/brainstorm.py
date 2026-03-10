"""
Brainstorming API router.

Provides:
  - POST   /api/brainstorm/              Create a session
  - GET    /api/brainstorm/              List sessions
  - GET    /api/brainstorm/{id}          Get session with ideas
  - POST   /api/brainstorm/{id}/ideas    Add a human idea
  - POST   /api/brainstorm/{id}/generate Run AI agents for one round
  - PATCH  /api/brainstorm/{id}          Update session (pause/complete)
  - DELETE /api/brainstorm/{id}          Delete session
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Annotated, Optional
from uuid import UUID

import anthropic
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_db_session
from app.core.ws_manager import manager
from app.models.brainstorm import BrainstormIdea, BrainstormSession, IdeaSource, SessionStatus
from app.schemas.brainstorm import (
    BrainstormIdeaCreate,
    BrainstormIdeaResponse,
    BrainstormSessionCreate,
    BrainstormSessionDetail,
    BrainstormSessionResponse,
    BrainstormSessionUpdate,
    GenerateIdeasRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]

# ─── Size configs ────────────────────────────────────────────────────────────
# small: quick, focused — only Haiku
# medium: balanced — Sonnet + Haiku
# large: deep — Opus + Sonnet + Haiku, more ideas per agent
SIZE_CONFIG = {
    "small":  {"models": ["haiku"],           "ideas_per_model": 2, "max_rounds": 2},
    "medium": {"models": ["sonnet", "haiku"], "ideas_per_model": 3, "max_rounds": 3},
    "large":  {"models": ["opus", "sonnet", "haiku"], "ideas_per_model": 3, "max_rounds": 5},
}

MODEL_MAP = {
    "opus":   "claude-opus-4-6",
    "sonnet": "claude-sonnet-4-6",
    "haiku":  "claude-haiku-4-5-20251001",
}

# Role descriptions tuned to each model's strengths
MODEL_ROLES = {
    "opus": "You are a senior strategist. Provide deep, architectural, non-obvious insights. Challenge assumptions. Identify risks and second-order effects. Be concise but substantive.",
    "sonnet": "You are a practical engineer. Provide concrete, actionable ideas with clear implementation paths. Focus on feasibility and trade-offs. Be direct.",
    "haiku": "You are a rapid ideator. Generate quick, diverse ideas. Cover edge cases and alternative approaches. Be brief — one or two sentences per idea.",
}


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _serialize_session(session: BrainstormSession, idea_count: int = 0) -> dict:
    return {
        "id": str(session.id),
        "title": session.title,
        "topic": session.topic,
        "context": session.context,
        "status": session.status.value if isinstance(session.status, SessionStatus) else session.status,
        "size": session.size,
        "max_rounds": session.max_rounds,
        "current_round": session.current_round,
        "created_by": session.created_by,
        "created_at": session.created_at.isoformat() if session.created_at else "",
        "updated_at": session.updated_at.isoformat() if session.updated_at else "",
        "idea_count": idea_count,
    }


def _serialize_idea(idea: BrainstormIdea) -> dict:
    return {
        "id": str(idea.id),
        "session_id": str(idea.session_id),
        "content": idea.content,
        "source": idea.source.value if isinstance(idea.source, IdeaSource) else idea.source,
        "round_number": idea.round_number,
        "score": idea.score,
        "parent_idea_id": str(idea.parent_idea_id) if idea.parent_idea_id else None,
        "created_at": idea.created_at.isoformat() if idea.created_at else "",
    }


async def _generate_ideas_from_model(
    model_key: str,
    topic: str,
    context: str | None,
    existing_ideas: list[dict],
    focus: str | None,
    count: int,
) -> list[str]:
    """Call a Claude model to generate brainstorming ideas.

    Requires ANTHROPIC_API_KEY to be set. If not available, AI idea generation
    should be done externally (e.g. via Claude Code subagents) by POSTing
    ideas to the /{session_id}/ideas endpoint with the appropriate source.
    """
    if not settings.ANTHROPIC_API_KEY:
        # No API key — return empty so the endpoint just advances the round.
        # External agents (Claude Code) will POST ideas separately.
        return []

    client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
    model_id = MODEL_MAP.get(model_key, MODEL_MAP["sonnet"])
    system_role = MODEL_ROLES.get(model_key, MODEL_ROLES["sonnet"])

    # Build context from existing ideas
    ideas_context = ""
    if existing_ideas:
        ideas_summary = "\n".join(
            f"- [{idea['source']}] {idea['content']}"
            for idea in existing_ideas[-20:]  # Last 20 ideas for context
        )
        ideas_context = f"\n\nExisting ideas so far:\n{ideas_summary}\n\nDo NOT repeat these. Build on them, challenge them, or go in new directions."

    focus_instruction = f"\n\nFocus for this round: {focus}" if focus else ""

    prompt = f"""Topic: {topic}
{f"Context: {context}" if context else ""}
{ideas_context}
{focus_instruction}

Generate exactly {count} distinct, substantive ideas. Each idea must be actionable and specific — no vague platitudes, no filler, no "consider doing X" without saying what X is.

Format: Return a JSON array of strings. Each string is one idea. Nothing else — no markdown, no explanation, just the JSON array."""

    try:
        response = await client.messages.create(
            model=model_id,
            max_tokens=1500,
            system=system_role,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text.strip()
        # Parse JSON array from response
        # Handle cases where model wraps in ```json ... ```
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        ideas = json.loads(text)
        if isinstance(ideas, list):
            return [str(idea) for idea in ideas[:count]]
    except Exception as e:
        logger.error(f"Error generating ideas from {model_key}: {e}")
        return [f"[{model_key} error: could not generate ideas]"]

    return []


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_session(payload: BrainstormSessionCreate, db: DBSession) -> dict:
    config = SIZE_CONFIG.get(payload.size, SIZE_CONFIG["medium"])
    session = BrainstormSession(
        title=payload.title,
        topic=payload.topic,
        context=payload.context,
        size=payload.size,
        max_rounds=config["max_rounds"],
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    result = _serialize_session(session, 0)
    await manager.broadcast(json.dumps({
        "type": "brainstorm_update", "action": "created",
        "id": str(session.id), "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return result


@router.get("/")
async def list_sessions(db: DBSession) -> dict:
    # Get sessions with idea counts
    stmt = (
        select(BrainstormSession, func.count(BrainstormIdea.id).label("idea_count"))
        .outerjoin(BrainstormIdea)
        .group_by(BrainstormSession.id)
        .order_by(BrainstormSession.created_at.desc())
    )
    result = await db.execute(stmt)
    rows = result.all()

    items = [_serialize_session(session, idea_count) for session, idea_count in rows]
    return {"items": items, "total": len(items)}


@router.get("/{session_id}")
async def get_session(session_id: str, db: DBSession) -> dict:
    stmt = (
        select(BrainstormSession)
        .options(selectinload(BrainstormSession.ideas))
        .where(BrainstormSession.id == UUID(session_id))
    )
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    data = _serialize_session(session, len(session.ideas))
    data["ideas"] = [_serialize_idea(idea) for idea in sorted(session.ideas, key=lambda i: i.created_at)]
    return data


@router.post("/{session_id}/ideas")
async def add_idea(session_id: str, payload: BrainstormIdeaCreate, db: DBSession) -> dict:
    stmt = select(BrainstormSession).where(BrainstormSession.id == UUID(session_id))
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    idea = BrainstormIdea(
        session_id=UUID(session_id),
        content=payload.content,
        source=IdeaSource(payload.source),
        round_number=session.current_round or 1,
        parent_idea_id=UUID(payload.parent_idea_id) if payload.parent_idea_id else None,
    )
    db.add(idea)
    await db.commit()
    await db.refresh(idea)

    result_data = _serialize_idea(idea)
    await manager.broadcast(json.dumps({
        "type": "brainstorm_update", "action": "idea_added",
        "id": str(session.id), "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return result_data


@router.post("/{session_id}/generate")
async def generate_ideas(session_id: str, payload: GenerateIdeasRequest, db: DBSession) -> dict:
    """Run AI agents for one brainstorming round."""
    stmt = (
        select(BrainstormSession)
        .options(selectinload(BrainstormSession.ideas))
        .where(BrainstormSession.id == UUID(session_id))
    )
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if session.status != SessionStatus.ACTIVE:
        raise HTTPException(status_code=400, detail="Session is not active")

    if session.current_round >= session.max_rounds:
        raise HTTPException(status_code=400, detail="Maximum rounds reached")

    # Advance round
    session.current_round += 1
    new_round = session.current_round

    config = SIZE_CONFIG.get(session.size, SIZE_CONFIG["medium"])
    models_to_use = payload.models or config["models"]
    ideas_per_model = config["ideas_per_model"]

    # Gather existing ideas for context
    existing = [_serialize_idea(i) for i in session.ideas]

    # Run all model calls in parallel
    tasks = []
    for model_key in models_to_use:
        if model_key in MODEL_MAP:
            tasks.append(
                _generate_ideas_from_model(
                    model_key, session.topic, session.context,
                    existing, payload.focus, ideas_per_model,
                )
            )

    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Store generated ideas
    new_ideas = []
    for model_key, model_result in zip(models_to_use, results):
        if isinstance(model_result, Exception):
            logger.error(f"Model {model_key} failed: {model_result}")
            continue
        for content in model_result:
            idea = BrainstormIdea(
                session_id=UUID(session_id),
                content=content,
                source=IdeaSource(model_key),
                round_number=new_round,
            )
            db.add(idea)
            new_ideas.append(idea)

    await db.commit()
    for idea in new_ideas:
        await db.refresh(idea)

    await manager.broadcast(json.dumps({
        "type": "brainstorm_update", "action": "round_generated",
        "id": str(session.id), "round": new_round,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }))

    return {
        "round": new_round,
        "ideas_generated": len(new_ideas),
        "ideas": [_serialize_idea(i) for i in new_ideas],
    }


@router.patch("/{session_id}")
async def update_session(session_id: str, payload: BrainstormSessionUpdate, db: DBSession) -> dict:
    stmt = select(BrainstormSession).where(BrainstormSession.id == UUID(session_id))
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if payload.title is not None:
        session.title = payload.title
    if payload.status is not None:
        session.status = SessionStatus(payload.status)

    await db.commit()
    await db.refresh(session)

    # Get idea count
    count_stmt = select(func.count(BrainstormIdea.id)).where(BrainstormIdea.session_id == UUID(session_id))
    count_result = await db.execute(count_stmt)
    idea_count = count_result.scalar() or 0

    result_data = _serialize_session(session, idea_count)
    await manager.broadcast(json.dumps({
        "type": "brainstorm_update", "action": "updated",
        "id": str(session.id), "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return result_data


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(session_id: str, db: DBSession) -> None:
    stmt = select(BrainstormSession).where(BrainstormSession.id == UUID(session_id))
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    await db.delete(session)
    await db.commit()

    await manager.broadcast(json.dumps({
        "type": "brainstorm_update", "action": "deleted",
        "id": session_id, "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
