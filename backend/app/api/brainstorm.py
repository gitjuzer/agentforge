"""
Brainstorming API router.

Follows proper brainwriting methodology:
  frame -> diverge -> cluster -> evaluate -> synthesize -> done

Endpoints:
  POST   /api/brainstorm/                                  Create session (starts in frame)
  GET    /api/brainstorm/                                  List sessions
  GET    /api/brainstorm/{id}                              Get session with ideas
  POST   /api/brainstorm/{id}/ideas                        Add an idea (diverge phase only)
  POST   /api/brainstorm/{id}/frame                        AI generates HMW questions (frame phase)
  POST   /api/brainstorm/{id}/generate                     Sequential brainwriting (diverge phase)
  POST   /api/brainstorm/{id}/auto-cluster                 AI clusters ideas (cluster phase)
  POST   /api/brainstorm/{id}/ideas/{idea_id}/evaluate     Human evaluates an idea (evaluate phase)
  POST   /api/brainstorm/{id}/ai-evaluate                  AI evaluates all ideas (evaluate phase)
  POST   /api/brainstorm/{id}/synthesize                   AI synthesizes top ideas (synthesize phase)
  PATCH  /api/brainstorm/{id}/ideas/{idea_id}/vote         Legacy vote (kept for compat)
  PATCH  /api/brainstorm/{id}/ideas/{idea_id}              Set group label (cluster phase)
  POST   /api/brainstorm/{id}/combine                      Merge ideas into proposal (legacy)
  PATCH  /api/brainstorm/{id}                              Advance phase / update title
  DELETE /api/brainstorm/{id}                              Delete session
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Annotated, Optional
from uuid import UUID

import anthropic
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_db_session
from app.core.security import get_current_user
from app.core.ws_manager import manager
from app.models.user import User
from app.models.brainstorm import BrainstormIdea, BrainstormSession, IdeaSource, IdeaType, SessionPhase
from app.schemas.brainstorm import (
    BrainstormIdeaCreate,
    BrainstormSessionCreate,
    BrainstormSessionUpdate,
    EvaluateIdeaRequest,
    GenerateIdeasRequest,
    IdeaGroupRequest,
    IdeaVoteRequest,
    MergeIdeasRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]

# ─── Size configs ────────────────────────────────────────────────────────────
SIZE_CONFIG = {
    "small":  {"models": ["sonnet"],           "ideas_per_model": 5,  "max_rounds": 2},
    "medium": {"models": ["opus", "sonnet"],   "ideas_per_model": 7,  "max_rounds": 3},
    "large":  {"models": ["opus", "sonnet", "haiku"], "ideas_per_model": 10, "max_rounds": 5},
}

MODEL_MAP = {
    "opus":   "claude-opus-4-6",
    "sonnet": "claude-sonnet-4-6",
    "haiku":  "claude-haiku-4-5-20251001",
}

MODEL_ROLES = {
    "opus": "You are a senior strategist. Think big picture, risks, second-order effects.",
    "sonnet": "You are a practical engineer. Focus on concrete, buildable, actionable ideas.",
    "haiku": "You are a rapid ideator. Diverse, creative, unexpected angles and connections.",
}

PHASE_ORDER = ["frame", "diverge", "cluster", "critique", "evaluate", "synthesize", "done"]


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _serialize_session(session: BrainstormSession, idea_count: int = 0) -> dict:
    phase_val = session.phase.value if isinstance(session.phase, SessionPhase) else session.phase
    return {
        "id": str(session.id),
        "title": session.title,
        "topic": session.topic,
        "context": session.context,
        "method": getattr(session, "method", "brainwriting") or "brainwriting",
        "phase": phase_val,
        "size": session.size,
        "max_rounds": session.max_rounds,
        "current_round": session.current_round,
        "created_by": session.created_by,
        "critique_data": json.loads(session.critique_data) if getattr(session, "critique_data", None) else None,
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
        "idea_type": getattr(idea, "idea_type", "new") or "new",
        "impact_score": getattr(idea, "impact_score", None),
        "feasibility_score": getattr(idea, "feasibility_score", None),
        "novelty_score": getattr(idea, "novelty_score", None),
        "score_count": getattr(idea, "score_count", 0) or 0,
        "critique_flag": getattr(idea, "critique_flag", None),
        "critique_reason": getattr(idea, "critique_reason", None),
        "created_at": idea.created_at.isoformat() if idea.created_at else "",
    }


def _get_client() -> anthropic.AsyncAnthropic:
    if not settings.ANTHROPIC_API_KEY:
        raise HTTPException(status_code=500, detail="Anthropic API key not configured")
    return anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)


def _strip_codeblock(text: str) -> str:
    """Remove markdown code fences from LLM output."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    return text


async def _call_model(model_key: str, system: str, prompt: str, max_tokens: int = 1500) -> str:
    """Call a Claude model and return the text response."""
    client = _get_client()
    model_id = MODEL_MAP.get(model_key, MODEL_MAP["sonnet"])
    response = await client.messages.create(
        model=model_id,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text.strip()


async def _broadcast(action: str, session_id: str, **extra: object) -> None:
    await manager.broadcast(json.dumps({
        "type": "brainstorm_update", "action": action,
        "id": session_id, "timestamp": datetime.now(timezone.utc).isoformat(),
        **extra,
    }))


async def _get_session(session_id: str, db: AsyncSession, load_ideas: bool = False) -> BrainstormSession:
    """Fetch a session or raise 404."""
    stmt = select(BrainstormSession).where(BrainstormSession.id == UUID(session_id))
    if load_ideas:
        stmt = stmt.options(selectinload(BrainstormSession.ideas))
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_session(payload: BrainstormSessionCreate, db: DBSession, current_user: CurrentUser) -> dict:
    config = SIZE_CONFIG.get(payload.size, SIZE_CONFIG["medium"])
    session = BrainstormSession(
        title=payload.title,
        topic=payload.topic,
        context=payload.context,
        size=payload.size,
        method="brainwriting",
        phase=SessionPhase.FRAME,
        max_rounds=config["max_rounds"],
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    await _broadcast("created", str(session.id))
    return _serialize_session(session, 0)


@router.get("/")
async def list_sessions(db: DBSession, current_user: CurrentUser) -> dict:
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
async def get_session(session_id: str, db: DBSession, current_user: CurrentUser) -> dict:
    session = await _get_session(session_id, db, load_ideas=True)
    data = _serialize_session(session, len(session.ideas))
    data["ideas"] = [_serialize_idea(idea) for idea in sorted(session.ideas, key=lambda i: i.created_at)]
    return data


# ─── Frame Phase ─────────────────────────────────────────────────────────────

@router.post("/{session_id}/frame")
async def frame_session(session_id: str, db: DBSession, current_user: CurrentUser) -> dict:
    """AI facilitator rephrases the topic as 'How Might We...' questions using Opus."""
    session = await _get_session(session_id, db)
    if session.phase != SessionPhase.FRAME:
        raise HTTPException(status_code=400, detail="Session is not in frame phase")

    system = (
        "You are an expert design thinking facilitator. "
        "Your job is to reframe a brainstorming topic into 'How Might We...' (HMW) questions. "
        "HMW questions should be open-ended, actionable, and explore different angles of the problem."
    )
    prompt = f"""Topic: {session.topic}
{f"Context: {session.context}" if session.context else ""}

Generate 3-5 'How Might We...' questions that reframe this topic for brainstorming.
Each question should explore a different angle or sub-problem.

Return a JSON array of strings. Nothing else."""

    try:
        text = await _call_model("opus", system, prompt)
        text = _strip_codeblock(text)
        questions = json.loads(text)
        if not isinstance(questions, list):
            raise ValueError("Expected JSON array")
    except Exception as e:
        logger.error(f"Frame generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"AI generation failed: {e}")

    new_ideas = []
    for q in questions:
        idea = BrainstormIdea(
            session_id=UUID(session_id),
            content=str(q),
            source=IdeaSource.OPUS,
            round_number=0,
            idea_type="new",
        )
        db.add(idea)
        new_ideas.append(idea)

    await db.commit()
    for idea in new_ideas:
        await db.refresh(idea)

    await _broadcast("framed", str(session.id))
    return {
        "questions": [str(q) for q in questions],
        "ideas_created": len(new_ideas),
    }


# ─── Diverge Phase (Brainwriting) ───────────────────────────────────────────

@router.post("/{session_id}/ideas")
async def add_idea(session_id: str, payload: BrainstormIdeaCreate, db: DBSession, current_user: CurrentUser) -> dict:
    session = await _get_session(session_id, db)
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
        idea_type=payload.idea_type,
    )
    db.add(idea)
    await db.commit()
    await db.refresh(idea)
    await _broadcast("idea_added", str(session.id))
    return _serialize_idea(idea)


@router.post("/{session_id}/generate")
async def generate_ideas(session_id: str, payload: GenerateIdeasRequest, db: DBSession, current_user: CurrentUser) -> dict:
    """Run sequential brainwriting: each agent sees ALL prior ideas and can build on them."""
    session = await _get_session(session_id, db, load_ideas=True)
    if session.phase != SessionPhase.DIVERGE:
        raise HTTPException(status_code=400, detail="Can only generate ideas during diverge phase")
    if session.current_round >= session.max_rounds:
        raise HTTPException(status_code=400, detail="Maximum rounds reached")

    session.current_round += 1
    new_round = session.current_round

    config = SIZE_CONFIG.get(session.size, SIZE_CONFIG["medium"])
    models_to_use = payload.models or config["models"]
    ideas_per_model = config["ideas_per_model"]

    # Collect existing ideas for context
    existing_ideas = [_serialize_idea(i) for i in session.ideas]
    all_new_ideas: list[BrainstormIdea] = []

    # Sequential brainwriting: each agent sees previous agents' output
    for model_key in models_to_use:
        if model_key not in MODEL_MAP:
            continue

        system_role = MODEL_ROLES.get(model_key, MODEL_ROLES["sonnet"])

        # Build context with ALL ideas (existing + newly generated this round)
        ideas_list = existing_ideas + [_serialize_idea(i) for i in all_new_ideas]
        ideas_summary = ""
        if ideas_list:
            ideas_summary = "\n".join(
                f"[{i+1}] {idea['content']} (type: {idea.get('idea_type', 'new')})"
                for i, idea in enumerate(ideas_list[-40:])
            )
            ideas_summary = f"\n\nExisting ideas (reference by number to build on them):\n{ideas_summary}"

        focus_instruction = f"\nFocus: {payload.focus}" if payload.focus else ""

        prompt = f"""Topic: {session.topic}
{f"Context: {session.context}" if session.context else ""}{ideas_summary}{focus_instruction}

You are participating in a brainwriting session. Generate exactly {ideas_per_model} contributions.
For EACH contribution, you MUST do one of:
- Add a completely new idea (type: "new")
- Build on an existing idea by extending or improving it (type: "build_on")
- Identify a pattern across multiple ideas and generalize it (type: "generalize")
- Combine two or more ideas into something greater (type: "combine")

Mix all four types! At least 1 of each type if generating 5+ ideas.

Return a JSON array of objects, each with:
- "content": the idea (1-2 sentences, specific and actionable)
- "type": "new" | "build_on" | "generalize" | "combine"
- "builds_on": null for new ideas, or the content of the idea it builds on/generalizes/combines

Return ONLY the JSON array. No other text."""

        try:
            text = await _call_model(model_key, system_role, prompt, max_tokens=1500)
            text = _strip_codeblock(text)
            parsed = json.loads(text)
            if not isinstance(parsed, list):
                continue

            for item in parsed[:ideas_per_model]:
                if isinstance(item, str):
                    # Fallback for simple string responses
                    content = item
                    idea_type = "new"
                    builds_on = None
                elif isinstance(item, dict):
                    content = item.get("content", str(item))
                    idea_type = item.get("type", "new")
                    builds_on = item.get("builds_on")
                else:
                    continue

                # Validate idea_type
                if idea_type not in ("new", "build_on", "generalize", "combine"):
                    idea_type = "new"

                # Try to find parent idea if builds_on is provided
                parent_id = None
                if builds_on and idea_type != "new":
                    # Search existing ideas for a match
                    for existing in ideas_list:
                        if builds_on.lower() in existing["content"].lower() or existing["content"].lower() in builds_on.lower():
                            parent_id = existing["id"]
                            break

                idea = BrainstormIdea(
                    session_id=UUID(session_id),
                    content=content,
                    source=IdeaSource(model_key),
                    round_number=new_round,
                    idea_type=idea_type,
                    is_combined=(idea_type == "combine"),
                    parent_idea_id=UUID(parent_id) if parent_id else None,
                )
                db.add(idea)
                all_new_ideas.append(idea)

        except Exception as e:
            logger.error(f"Model {model_key} failed during brainwriting: {e}")
            continue

    await db.commit()
    for idea in all_new_ideas:
        await db.refresh(idea)

    await _broadcast("round_generated", str(session.id), round=new_round)
    return {
        "round": new_round,
        "ideas_generated": len(all_new_ideas),
        "ideas": [_serialize_idea(i) for i in all_new_ideas],
    }


# ─── Cluster Phase ──────────────────────────────────────────────────────────

@router.post("/{session_id}/auto-cluster")
async def auto_cluster(session_id: str, db: DBSession, current_user: CurrentUser) -> dict:
    """Uses Sonnet to analyze all ideas and suggest cluster labels."""
    session = await _get_session(session_id, db, load_ideas=True)
    if session.phase != SessionPhase.CLUSTER:
        raise HTTPException(status_code=400, detail="Session is not in cluster phase")

    ideas = [i for i in session.ideas if not i.is_combined or i.idea_type != "combine"]
    if not ideas:
        raise HTTPException(status_code=400, detail="No ideas to cluster")

    ideas_text = "\n".join(
        f"[{str(idea.id)}] {idea.content}" for idea in ideas
    )

    system = "You are an expert at organizing and categorizing ideas. Group related ideas into meaningful clusters."
    prompt = f"""Here are brainstorming ideas for the topic: {session.topic}

{ideas_text}

Group these ideas into 3-7 thematic clusters. Each cluster should have a short, descriptive label (2-5 words).

Return a JSON object where keys are cluster labels and values are arrays of idea IDs.
Example: {{"User Experience": ["id1", "id2"], "Technical Architecture": ["id3", "id4"]}}

Return ONLY the JSON object. No other text."""

    try:
        text = await _call_model("sonnet", system, prompt, max_tokens=2000)
        text = _strip_codeblock(text)
        clusters = json.loads(text)
        if not isinstance(clusters, dict):
            raise ValueError("Expected JSON object")
    except Exception as e:
        logger.error(f"Auto-cluster failed: {e}")
        raise HTTPException(status_code=500, detail=f"AI clustering failed: {e}")

    # Apply cluster labels to ideas
    ideas_updated = 0
    idea_map = {str(idea.id): idea for idea in ideas}
    for label, idea_ids in clusters.items():
        for idea_id in idea_ids:
            if idea_id in idea_map:
                idea_map[idea_id].group_label = label
                ideas_updated += 1

    await db.commit()
    await _broadcast("ideas_clustered", str(session.id))
    return {
        "clusters": clusters,
        "ideas_updated": ideas_updated,
    }


@router.patch("/{session_id}/ideas/{idea_id}")
async def update_idea(session_id: str, idea_id: str, payload: IdeaGroupRequest, db: DBSession, current_user: CurrentUser) -> dict:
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


# ─── Critique Phase ────────────────────────────────────────────────────────

@router.post("/{session_id}/critique")
async def critique_ideas(session_id: str, db: DBSession, current_user: CurrentUser) -> dict:
    """Opus acts as devil's advocate, challenging each cluster of ideas.

    For each cluster, the critic asks:
    - Does this solve a REAL problem or an imagined one?
    - Does this belong in THIS system or does another tool do it better?
    - What's the opportunity cost of building this?
    - Who specifically would use this and when?
    - What's the strongest argument AGAINST this idea?

    Returns critique per cluster + adjusted idea annotations (flagged as
    "challenged", "defended", or "killed").
    """
    session = await _get_session(session_id, db, load_ideas=True)
    if session.phase != SessionPhase.CRITIQUE:
        raise HTTPException(status_code=400, detail="Session is not in critique phase")

    ideas = [i for i in session.ideas if not i.is_combined]
    if not ideas:
        raise HTTPException(status_code=400, detail="No ideas to critique")

    # Group ideas by cluster
    clusters: dict[str, list] = {}
    for idea in ideas:
        label = idea.group_label or "Unclustered"
        if label not in clusters:
            clusters[label] = []
        clusters[label].append(idea)

    # Build the critique prompt with ALL clusters
    cluster_text = ""
    for label, cluster_ideas in clusters.items():
        ideas_in_cluster = "\n".join(
            f"  - [{str(idea.id)[:8]}] {idea.content}" for idea in cluster_ideas
        )
        cluster_text += f"\n**{label}** ({len(cluster_ideas)} ideas):\n{ideas_in_cluster}\n"

    system = (
        "You are a ruthless devil's advocate and critical thinker. Your job is to "
        "challenge brainstorming ideas BEFORE they get scored and prioritized. "
        "You prevent teams from wasting time on ideas that sound good but are wrong, "
        "unnecessary, or better solved by existing tools. Be specific and constructive — "
        "don't just say 'bad idea', explain exactly WHY it's flawed and what should "
        "replace it. If an idea IS genuinely good, say so and explain why it survives scrutiny."
    )

    prompt = f"""Topic: {session.topic}
{f"Context: {session.context}" if session.context else ""}

Here are the clustered brainstorming ideas to critique:
{cluster_text}

For EACH cluster, provide a critical review answering:
1. **Reality check**: Does this solve a real problem that actual users face daily, or is it a solution looking for a problem?
2. **Right tool?**: Does this belong in THIS system, or does an existing tool (IDE, GitHub, Jira, etc.) already do it better?
3. **Opportunity cost**: What are we NOT building while we build this? Is it worth the trade-off?
4. **Who uses it?**: Name the specific user and scenario. If you can't, it's probably not needed.
5. **Kill or keep**: Should this cluster survive? If partial, which specific ideas should be killed vs kept?

Also flag individual ideas:
- "kill": This idea should be dropped (explain why in 1 sentence)
- "challenge": This idea has merit but needs rethinking (explain the flaw)
- "defend": This idea survives scrutiny (explain why it's genuinely valuable)

Return a JSON object:
{{
  "cluster_critiques": {{
    "Cluster Name": {{
      "reality_check": "...",
      "right_tool": "...",
      "opportunity_cost": "...",
      "who_uses_it": "...",
      "verdict": "kill | rethink | keep",
      "summary": "1-sentence verdict"
    }}
  }},
  "idea_flags": {{
    "idea_id_prefix": {{
      "flag": "kill | challenge | defend",
      "reason": "1-sentence explanation"
    }}
  }}
}}

Be genuinely critical. A good critique session kills 20-40% of ideas.
Return ONLY the JSON object."""

    try:
        text = await _call_model("opus", system, prompt, max_tokens=4000)
        text = _strip_codeblock(text)
        critique = json.loads(text)
        if not isinstance(critique, dict):
            raise ValueError("Expected JSON object")
    except Exception as e:
        logger.error(f"Critique failed: {e}")
        raise HTTPException(status_code=500, detail=f"AI critique failed: {e}")

    cluster_critiques = critique.get("cluster_critiques", {})
    idea_flags = critique.get("idea_flags", {})

    # Store cluster-level critiques on the session
    session.critique_data = json.dumps(cluster_critiques)

    # Store per-idea critique flag + reason on each idea
    flagged_count = {"kill": 0, "challenge": 0, "defend": 0}
    idea_map = {str(idea.id)[:8]: idea for idea in ideas}
    for idea_prefix, flag_data in idea_flags.items():
        if not isinstance(flag_data, dict):
            continue
        flag = flag_data.get("flag", "")
        reason = flag_data.get("reason", "")
        if idea_prefix in idea_map and flag in ("kill", "challenge", "defend"):
            idea = idea_map[idea_prefix]
            idea.critique_flag = flag
            idea.critique_reason = reason
            flagged_count[flag] += 1

    await db.commit()
    await _broadcast("ideas_critiqued", str(session.id))

    return {
        "cluster_critiques": cluster_critiques,
        "idea_flags": idea_flags,
        "flagged": flagged_count,
    }


# ─── Evaluate Phase ─────────────────────────────────────────────────────────

@router.post("/{session_id}/ideas/{idea_id}/evaluate")
async def evaluate_idea(session_id: str, idea_id: str, payload: EvaluateIdeaRequest, db: DBSession, current_user: CurrentUser) -> dict:
    """Human or API evaluation of an idea on impact, feasibility, novelty (0-10)."""
    session = await _get_session(session_id, db)
    if session.phase != SessionPhase.EVALUATE:
        raise HTTPException(status_code=400, detail="Session is not in evaluate phase")

    stmt = select(BrainstormIdea).where(
        BrainstormIdea.id == UUID(idea_id),
        BrainstormIdea.session_id == UUID(session_id),
    )
    result = await db.execute(stmt)
    idea = result.scalar_one_or_none()
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")

    # Running average
    n = idea.score_count or 0
    if n == 0:
        idea.impact_score = payload.impact
        idea.feasibility_score = payload.feasibility
        idea.novelty_score = payload.novelty
    else:
        idea.impact_score = ((idea.impact_score or 0) * n + payload.impact) / (n + 1)
        idea.feasibility_score = ((idea.feasibility_score or 0) * n + payload.feasibility) / (n + 1)
        idea.novelty_score = ((idea.novelty_score or 0) * n + payload.novelty) / (n + 1)
    idea.score_count = n + 1

    await db.commit()
    await db.refresh(idea)
    await _broadcast("idea_evaluated", session_id)
    return _serialize_idea(idea)


@router.post("/{session_id}/ai-evaluate")
async def ai_evaluate(session_id: str, db: DBSession, current_user: CurrentUser) -> dict:
    """AI agents score all ideas on impact, feasibility, and novelty."""
    session = await _get_session(session_id, db, load_ideas=True)
    if session.phase != SessionPhase.EVALUATE:
        raise HTTPException(status_code=400, detail="Session is not in evaluate phase")

    ideas = [i for i in session.ideas if i.idea_type != "combine" or not i.is_combined]
    if not ideas:
        raise HTTPException(status_code=400, detail="No ideas to evaluate")

    ideas_text = "\n".join(
        f"[{str(idea.id)}] {idea.content}" for idea in ideas
    )

    system = (
        "You are an expert evaluator of ideas. Score each idea on three criteria: "
        "impact (potential value if implemented), feasibility (how realistic to implement), "
        "and novelty (how original/creative). Be critical and differentiate scores."
    )
    prompt = f"""Topic: {session.topic}
{f"Context: {session.context}" if session.context else ""}

Ideas to evaluate:
{ideas_text}

Score EACH idea on 3 criteria (0-10 scale, use decimals for precision):
- impact: How much value would this create?
- feasibility: How realistic is this to implement?
- novelty: How original and creative is this?

Return a JSON object mapping idea IDs to scores.
Example: {{"id1": {{"impact": 7.5, "feasibility": 8.0, "novelty": 6.5}}, ...}}

Return ONLY the JSON object. No other text."""

    try:
        text = await _call_model("sonnet", system, prompt, max_tokens=3000)
        text = _strip_codeblock(text)
        scores = json.loads(text)
        if not isinstance(scores, dict):
            raise ValueError("Expected JSON object")
    except Exception as e:
        logger.error(f"AI evaluation failed: {e}")
        raise HTTPException(status_code=500, detail=f"AI evaluation failed: {e}")

    idea_map = {str(idea.id): idea for idea in ideas}
    evaluated_count = 0
    for idea_id_str, score_data in scores.items():
        if idea_id_str not in idea_map:
            continue
        if not isinstance(score_data, dict):
            continue
        idea = idea_map[idea_id_str]
        impact = float(score_data.get("impact", 5))
        feasibility = float(score_data.get("feasibility", 5))
        novelty = float(score_data.get("novelty", 5))

        # Clamp 0-10
        impact = max(0, min(10, impact))
        feasibility = max(0, min(10, feasibility))
        novelty = max(0, min(10, novelty))

        n = idea.score_count or 0
        if n == 0:
            idea.impact_score = impact
            idea.feasibility_score = feasibility
            idea.novelty_score = novelty
        else:
            idea.impact_score = ((idea.impact_score or 0) * n + impact) / (n + 1)
            idea.feasibility_score = ((idea.feasibility_score or 0) * n + feasibility) / (n + 1)
            idea.novelty_score = ((idea.novelty_score or 0) * n + novelty) / (n + 1)
        idea.score_count = n + 1
        evaluated_count += 1

    await db.commit()
    await _broadcast("ai_evaluated", str(session.id))
    return {
        "evaluated": evaluated_count,
        "total_ideas": len(ideas),
    }


# ─── Legacy Vote (kept for backward compat) ─────────────────────────────────

@router.patch("/{session_id}/ideas/{idea_id}/vote")
async def vote_idea(session_id: str, idea_id: str, payload: IdeaVoteRequest, db: DBSession, current_user: CurrentUser) -> dict:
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


# ─── Combine (legacy, kept for compat) ──────────────────────────────────────

@router.post("/{session_id}/combine")
async def combine_ideas(session_id: str, payload: MergeIdeasRequest, db: DBSession, current_user: CurrentUser) -> dict:
    session = await _get_session(session_id, db)

    idea = BrainstormIdea(
        session_id=UUID(session_id),
        content=payload.combined_content,
        source=IdeaSource.HUMAN,
        round_number=session.current_round,
        is_combined=True,
        idea_type="combine",
        parent_idea_id=UUID(payload.idea_ids[0]) if payload.idea_ids else None,
    )
    db.add(idea)
    await db.commit()
    await db.refresh(idea)
    await _broadcast("ideas_combined", session_id)
    return _serialize_idea(idea)


# ─── Synthesize Phase ───────────────────────────────────────────────────────

@router.post("/{session_id}/synthesize")
async def synthesize(session_id: str, db: DBSession, current_user: CurrentUser) -> dict:
    """Opus analyzes top-scored ideas and produces actionable proposals."""
    session = await _get_session(session_id, db, load_ideas=True)
    if session.phase != SessionPhase.SYNTHESIZE:
        raise HTTPException(status_code=400, detail="Session is not in synthesize phase")

    # Get top ideas by composite score
    scored_ideas = [
        i for i in session.ideas
        if i.score_count and i.score_count > 0
    ]
    if not scored_ideas:
        # Fall back to all non-combined ideas
        scored_ideas = [i for i in session.ideas if not i.is_combined]

    def composite_score(idea: BrainstormIdea) -> float:
        impact = idea.impact_score or 0
        feasibility = idea.feasibility_score or 0
        novelty = idea.novelty_score or 0
        return impact * 0.4 + feasibility * 0.3 + novelty * 0.3

    scored_ideas.sort(key=composite_score, reverse=True)
    top_ideas = scored_ideas[:15]

    ideas_text = "\n".join(
        f"- {idea.content} [impact={idea.impact_score or '?'}, "
        f"feasibility={idea.feasibility_score or '?'}, novelty={idea.novelty_score or '?'}, "
        f"cluster={idea.group_label or 'unclustered'}]"
        for idea in top_ideas
    )

    system = (
        "You are a senior strategist synthesizing brainstorming results into actionable proposals. "
        "Create concrete, implementable proposals that combine the best ideas."
    )
    prompt = f"""Topic: {session.topic}
{f"Context: {session.context}" if session.context else ""}

Top-scored ideas from brainstorming:
{ideas_text}

Synthesize these into 3-5 actionable proposals. Each proposal should:
1. Combine insights from multiple ideas
2. Be specific and implementable
3. Include a brief rationale

Return a JSON array of objects with:
- "content": the proposal (2-3 sentences)
- "rationale": why this proposal is strong (1 sentence)

Return ONLY the JSON array. No other text."""

    try:
        text = await _call_model("opus", system, prompt, max_tokens=2000)
        text = _strip_codeblock(text)
        proposals = json.loads(text)
        if not isinstance(proposals, list):
            raise ValueError("Expected JSON array")
    except Exception as e:
        logger.error(f"Synthesis failed: {e}")
        raise HTTPException(status_code=500, detail=f"AI synthesis failed: {e}")

    new_ideas = []
    for proposal in proposals:
        content = proposal.get("content", str(proposal)) if isinstance(proposal, dict) else str(proposal)
        rationale = proposal.get("rationale", "") if isinstance(proposal, dict) else ""
        full_content = f"{content}\n\nRationale: {rationale}" if rationale else content

        idea = BrainstormIdea(
            session_id=UUID(session_id),
            content=full_content,
            source=IdeaSource.OPUS,
            round_number=session.current_round,
            is_combined=True,
            idea_type="combine",
        )
        db.add(idea)
        new_ideas.append(idea)

    await db.commit()
    for idea in new_ideas:
        await db.refresh(idea)

    await _broadcast("synthesized", str(session.id))
    return {
        "proposals": [_serialize_idea(i) for i in new_ideas],
    }


# ─── Convert Ideas to Tasks ────────────────────────────────────────────────

class ConvertIdeasRequest(BaseModel):
    idea_ids: list[str]
    sprint_id: str | None = None
    default_priority: int = 3

@router.post("/{session_id}/convert")
async def convert_ideas_to_tasks(session_id: str, payload: ConvertIdeasRequest, db: DBSession, current_user: CurrentUser) -> dict:
    """Convert selected brainstorm ideas into tasks on the board.

    Each idea becomes a task with:
    - title: extracted from idea content (first sentence or bold text)
    - description: full idea content + brainstorm lineage
    - brainstorm_idea_id: FK back to the originating idea
    - priority & sprint: from request payload
    """
    session = await _get_session(session_id, db, load_ideas=True)

    idea_map = {str(idea.id): idea for idea in session.ideas}
    selected = [idea_map[iid] for iid in payload.idea_ids if iid in idea_map]

    if not selected:
        raise HTTPException(status_code=400, detail="No valid ideas selected")

    from app.models.database import Task, TaskStatus

    created_tasks = []
    for idea in selected:
        # Extract title: use bold text if present, else first sentence
        content = idea.content
        title = content
        if "**" in content:
            # Extract text between first ** **
            start = content.index("**") + 2
            end = content.index("**", start)
            title = content[start:end]
        elif "\n" in content:
            title = content.split("\n")[0]

        # Truncate title to 255 chars
        title = title[:255].strip()
        if not title:
            title = content[:100].strip()

        # Build description with lineage
        description = content
        if idea.group_label:
            description += f"\n\n**Cluster:** {idea.group_label}"
        if idea.impact_score is not None:
            description += (
                f"\n**Scores:** Impact: {idea.impact_score:.1f} | "
                f"Feasibility: {idea.feasibility_score:.1f} | "
                f"Novelty: {idea.novelty_score:.1f}"
            )
        if idea.critique_flag:
            description += f"\n**Critique:** {idea.critique_flag} — {idea.critique_reason or ''}"
        description += f"\n\n*From brainstorm: \"{session.title}\"*"

        task = Task(
            title=title,
            description=description,
            status=TaskStatus.TODO,
            priority=payload.default_priority,
            sprint_id=UUID(payload.sprint_id) if payload.sprint_id else None,
            brainstorm_idea_id=idea.id,
        )
        db.add(task)
        created_tasks.append(task)

    await db.commit()
    for t in created_tasks:
        await db.refresh(t)

    await _broadcast("ideas_converted", str(session.id), task_count=len(created_tasks))

    return {
        "created": len(created_tasks),
        "tasks": [
            {
                "id": str(t.id),
                "title": t.title,
                "status": t.status.value if hasattr(t.status, 'value') else t.status,
                "brainstorm_idea_id": str(t.brainstorm_idea_id) if t.brainstorm_idea_id else None,
            }
            for t in created_tasks
        ],
    }


# ─── Session Management ─────────────────────────────────────────────────────

@router.patch("/{session_id}")
async def update_session(session_id: str, payload: BrainstormSessionUpdate, db: DBSession, current_user: CurrentUser) -> dict:
    session = await _get_session(session_id, db)

    if payload.title is not None:
        session.title = payload.title

    if payload.phase is not None:
        # Validate forward-only phase transition
        current_phase = session.phase.value if isinstance(session.phase, SessionPhase) else session.phase
        current_idx = PHASE_ORDER.index(current_phase) if current_phase in PHASE_ORDER else -1
        new_idx = PHASE_ORDER.index(payload.phase) if payload.phase in PHASE_ORDER else -1
        if new_idx <= current_idx:
            raise HTTPException(status_code=400, detail=f"Cannot go back from {current_phase} to {payload.phase}")
        if new_idx != current_idx + 1:
            raise HTTPException(status_code=400, detail=f"Must advance to {PHASE_ORDER[current_idx + 1]}, cannot skip to {payload.phase}")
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
async def delete_session(session_id: str, db: DBSession, current_user: CurrentUser) -> None:
    session = await _get_session(session_id, db)
    await db.delete(session)
    await db.commit()
    await _broadcast("deleted", session_id)
