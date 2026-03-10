"""
Brainstorming API router.

Follows real brainstorming methodology:
  diverge → cluster → vote → combine → done

Endpoints:
  POST   /api/brainstorm/                          Create session (starts in diverge)
  GET    /api/brainstorm/                          List sessions
  GET    /api/brainstorm/{id}                      Get session with ideas
  POST   /api/brainstorm/{id}/ideas                Add an idea (diverge phase only)
  POST   /api/brainstorm/{id}/generate             AI agents generate ideas (diverge only)
  PATCH  /api/brainstorm/{id}/ideas/{idea_id}/vote Vote on an idea (vote phase)
  PATCH  /api/brainstorm/{id}/ideas/{idea_id}      Set group label (cluster phase)
  POST   /api/brainstorm/{id}/combine              Merge ideas into proposal (combine phase)
  PATCH  /api/brainstorm/{id}                      Advance phase / update title
  DELETE /api/brainstorm/{id}                      Delete session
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
from app.models.brainstorm import BrainstormIdea, BrainstormSession, IdeaSource, SessionPhase
from app.schemas.brainstorm import (
    BrainstormIdeaCreate,
    BrainstormSessionCreate,
    BrainstormSessionUpdate,
    GenerateIdeasRequest,
    IdeaGroupRequest,
    IdeaVoteRequest,
    MergeIdeasRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]

# ─── Size configs ────────────────────────────────────────────────────────────
# Atomic ideas: many short ones per agent
SIZE_CONFIG = {
    "small":  {"models": ["haiku"],           "ideas_per_model": 5,  "max_rounds": 2},
    "medium": {"models": ["sonnet", "haiku"], "ideas_per_model": 7,  "max_rounds": 3},
    "large":  {"models": ["opus", "sonnet", "haiku"], "ideas_per_model": 10, "max_rounds": 5},
}

MODEL_MAP = {
    "opus":   "claude-opus-4-6",
    "sonnet": "claude-sonnet-4-6",
    "haiku":  "claude-haiku-4-5-20251001",
}

MODEL_ROLES = {
    "opus": "You are a senior strategist. Think big picture, risks, second-order effects. Every idea must be ONE sentence, max 20 words.",
    "sonnet": "You are a practical engineer. Focus on concrete, buildable ideas. Every idea must be ONE sentence, max 20 words.",
    "haiku": "You are a rapid ideator. Diverse, creative, unexpected angles. Every idea must be ONE sentence, max 20 words.",
}

PHASE_ORDER = ["diverge", "cluster", "vote", "combine", "done"]


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _serialize_session(session: BrainstormSession, idea_count: int = 0) -> dict:
    phase_val = session.phase.value if isinstance(session.phase, SessionPhase) else session.phase
    return {
        "id": str(session.id),
        "title": session.title,
        "topic": session.topic,
        "context": session.context,
        "phase": phase_val,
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
        "author_id": str(idea.author_id) if idea.author_id else None,
        "author_nickname": idea.author_nickname,
        "round_number": idea.round_number,
        "votes": idea.votes,
        "group_label": idea.group_label,
        "is_combined": idea.is_combined,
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
    """Call a Claude model to generate short, atomic brainstorming ideas."""
    if not settings.ANTHROPIC_API_KEY:
        return []

    client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
    model_id = MODEL_MAP.get(model_key, MODEL_MAP["sonnet"])
    system_role = MODEL_ROLES.get(model_key, MODEL_ROLES["sonnet"])

    ideas_context = ""
    if existing_ideas:
        ideas_summary = "\n".join(
            f"- {idea['content']}" for idea in existing_ideas[-30:]
        )
        ideas_context = f"\n\nExisting ideas (do NOT repeat):\n{ideas_summary}"

    focus_instruction = f"\nFocus: {focus}" if focus else ""

    prompt = f"""Topic: {topic}
{f"Context: {context}" if context else ""}{ideas_context}{focus_instruction}

Generate exactly {count} SHORT, ATOMIC ideas. Rules:
- Each idea is ONE sentence, max 20 words
- Specific and actionable — no vague suggestions
- No numbering, no explanations, no qualifiers
- Return a JSON array of strings. Nothing else."""

    try:
        response = await client.messages.create(
            model=model_id,
            max_tokens=800,
            system=system_role,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        ideas = json.loads(text)
        if isinstance(ideas, list):
            return [str(idea) for idea in ideas[:count]]
    except Exception as e:
        logger.error(f"Error generating ideas from {model_key}: {e}")

    return []


async def _broadcast(action: str, session_id: str, **extra: object) -> None:
    await manager.broadcast(json.dumps({
        "type": "brainstorm_update", "action": action,
        "id": session_id, "timestamp": datetime.now(timezone.utc).isoformat(),
        **extra,
    }))


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_session(payload: BrainstormSessionCreate, db: DBSession) -> dict:
    config = SIZE_CONFIG.get(payload.size, SIZE_CONFIG["medium"])
    session = BrainstormSession(
        title=payload.title,
        topic=payload.topic,
        context=payload.context,
        size=payload.size,
        phase=SessionPhase.DIVERGE,
        max_rounds=config["max_rounds"],
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    await _broadcast("created", str(session.id))
    return _serialize_session(session, 0)


@router.get("/")
async def list_sessions(db: DBSession) -> dict:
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
    if session.phase != SessionPhase.DIVERGE:
        raise HTTPException(status_code=400, detail="Can only add ideas during diverge phase")

    idea = BrainstormIdea(
        session_id=UUID(session_id),
        content=payload.content,
        source=IdeaSource(payload.source),
        author_id=UUID(payload.author_id) if payload.author_id else None,
        author_nickname=payload.author_nickname,
        round_number=session.current_round or 1,
        parent_idea_id=UUID(payload.parent_idea_id) if payload.parent_idea_id else None,
    )
    db.add(idea)
    await db.commit()
    await db.refresh(idea)
    await _broadcast("idea_added", str(session.id))
    return _serialize_idea(idea)


@router.post("/{session_id}/generate")
async def generate_ideas(session_id: str, payload: GenerateIdeasRequest, db: DBSession) -> dict:
    """Run AI agents for one diverge round."""
    stmt = (
        select(BrainstormSession)
        .options(selectinload(BrainstormSession.ideas))
        .where(BrainstormSession.id == UUID(session_id))
    )
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.phase != SessionPhase.DIVERGE:
        raise HTTPException(status_code=400, detail="Can only generate ideas during diverge phase")
    if session.current_round >= session.max_rounds:
        raise HTTPException(status_code=400, detail="Maximum rounds reached")

    session.current_round += 1
    new_round = session.current_round

    config = SIZE_CONFIG.get(session.size, SIZE_CONFIG["medium"])
    models_to_use = payload.models or config["models"]
    ideas_per_model = config["ideas_per_model"]

    existing = [_serialize_idea(i) for i in session.ideas]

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

    await _broadcast("round_generated", str(session.id), round=new_round)
    return {
        "round": new_round,
        "ideas_generated": len(new_ideas),
        "ideas": [_serialize_idea(i) for i in new_ideas],
    }


@router.patch("/{session_id}/ideas/{idea_id}/vote")
async def vote_idea(session_id: str, idea_id: str, payload: IdeaVoteRequest, db: DBSession) -> dict:
    stmt = select(BrainstormIdea).where(
        BrainstormIdea.id == UUID(idea_id),
        BrainstormIdea.session_id == UUID(session_id),
    )
    result = await db.execute(stmt)
    idea = result.scalar_one_or_none()
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")

    idea.votes += 1 if payload.direction == "up" else -1
    await db.commit()
    await db.refresh(idea)
    await _broadcast("idea_voted", session_id)
    return _serialize_idea(idea)


@router.patch("/{session_id}/ideas/{idea_id}")
async def update_idea(session_id: str, idea_id: str, payload: IdeaGroupRequest, db: DBSession) -> dict:
    stmt = select(BrainstormIdea).where(
        BrainstormIdea.id == UUID(idea_id),
        BrainstormIdea.session_id == UUID(session_id),
    )
    result = await db.execute(stmt)
    idea = result.scalar_one_or_none()
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")

    idea.group_label = payload.group_label
    await db.commit()
    await db.refresh(idea)
    await _broadcast("idea_grouped", session_id)
    return _serialize_idea(idea)


@router.post("/{session_id}/combine")
async def combine_ideas(session_id: str, payload: MergeIdeasRequest, db: DBSession) -> dict:
    stmt = select(BrainstormSession).where(BrainstormSession.id == UUID(session_id))
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Create combined idea linked to first source
    idea = BrainstormIdea(
        session_id=UUID(session_id),
        content=payload.combined_content,
        source=IdeaSource.HUMAN,
        round_number=session.current_round,
        is_combined=True,
        parent_idea_id=UUID(payload.idea_ids[0]) if payload.idea_ids else None,
    )
    db.add(idea)
    await db.commit()
    await db.refresh(idea)
    await _broadcast("ideas_combined", session_id)
    return _serialize_idea(idea)


@router.patch("/{session_id}")
async def update_session(session_id: str, payload: BrainstormSessionUpdate, db: DBSession) -> dict:
    stmt = select(BrainstormSession).where(BrainstormSession.id == UUID(session_id))
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if payload.title is not None:
        session.title = payload.title

    if payload.phase is not None:
        # Validate forward-only phase transition
        current_phase = session.phase.value if isinstance(session.phase, SessionPhase) else session.phase
        current_idx = PHASE_ORDER.index(current_phase) if current_phase in PHASE_ORDER else -1
        new_idx = PHASE_ORDER.index(payload.phase) if payload.phase in PHASE_ORDER else -1
        if new_idx <= current_idx:
            raise HTTPException(status_code=400, detail=f"Cannot go back from {current_phase} to {payload.phase}")
        session.phase = SessionPhase(payload.phase)

    await db.commit()
    await db.refresh(session)

    count_stmt = select(func.count(BrainstormIdea.id)).where(BrainstormIdea.session_id == UUID(session_id))
    count_result = await db.execute(count_stmt)
    idea_count = count_result.scalar() or 0

    result_data = _serialize_session(session, idea_count)
    await _broadcast("phase_changed", session_id)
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
    await _broadcast("deleted", session_id)
