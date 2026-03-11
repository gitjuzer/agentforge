"""
Dashboard metrics API router.

Provides a single endpoint that aggregates real data from task, sprint,
agent, chat, and brainstorm tables for the frontend metrics dashboard.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select, func, case
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.models.database import Task, TaskStatus, Sprint
from app.models.agent_heartbeat import AgentHeartbeat
from app.models.chat import ChatMessage as ChatMessageModel
from app.models.brainstorm import BrainstormSession, BrainstormIdea

logger = logging.getLogger(__name__)

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]

# How many seconds before an agent is considered offline
OFFLINE_THRESHOLD_SECONDS = 30

# Priority integer -> label mapping (1=critical,2=high,3=medium,4=low,5=low)
# Based on schema: priority int 1–5, default 3
_PRIORITY_LABEL: dict[int, str] = {
    1: "critical",
    2: "high",
    3: "medium",
    4: "low",
    5: "low",
}


@router.get("/dashboard", summary="Aggregated dashboard metrics from real data")
async def dashboard_metrics(db: DBSession) -> dict:
    """
    Return a comprehensive metrics snapshot built from live database tables:
    tasks, sprints, agent_heartbeats, chat_messages, brainstorm_sessions,
    brainstorm_ideas.

    No authentication required — metrics are intentionally public.
    """
    now = datetime.now(timezone.utc)
    seven_days_ago = now - timedelta(days=7)
    thirty_days_ago = now - timedelta(days=30)
    twenty_four_hours_ago = now - timedelta(hours=24)

    # ------------------------------------------------------------------
    # Task summary
    # ------------------------------------------------------------------
    all_tasks_result = await db.execute(select(Task))
    all_tasks: list[Task] = all_tasks_result.scalars().all()

    total_tasks = len(all_tasks)

    by_status: dict[str, int] = {s.value: 0 for s in TaskStatus}
    by_priority: dict[str, int] = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    total_story_points = 0
    story_point_count = 0
    done_count = 0

    for task in all_tasks:
        by_status[task.status.value if hasattr(task.status, "value") else task.status] = \
            by_status.get(task.status.value if hasattr(task.status, "value") else task.status, 0) + 1
        label = _PRIORITY_LABEL.get(task.priority, "medium")
        by_priority[label] = by_priority.get(label, 0) + 1
        if task.story_points is not None:
            total_story_points += task.story_points
            story_point_count += 1
        if (task.status.value if hasattr(task.status, "value") else task.status) == TaskStatus.DONE.value:
            done_count += 1

    avg_story_points = round(total_story_points / story_point_count, 1) if story_point_count > 0 else 0.0
    completion_rate = round(done_count / total_tasks * 100, 1) if total_tasks > 0 else 0.0

    task_summary = {
        "total": total_tasks,
        "by_status": by_status,
        "by_priority": by_priority,
        "avg_story_points": avg_story_points,
        "completion_rate": completion_rate,
    }

    # ------------------------------------------------------------------
    # Velocity
    # ------------------------------------------------------------------
    done_tasks = [
        t for t in all_tasks
        if (t.status.value if hasattr(t.status, "value") else t.status) == TaskStatus.DONE.value
    ]

    def _ensure_tz(dt: datetime) -> datetime:
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    tasks_done_last_7d = sum(
        1 for t in done_tasks if _ensure_tz(t.updated_at) >= seven_days_ago
    )
    tasks_done_last_30d = sum(
        1 for t in done_tasks if _ensure_tz(t.updated_at) >= thirty_days_ago
    )
    story_points_done_last_7d = sum(
        (t.story_points or 0) for t in done_tasks if _ensure_tz(t.updated_at) >= seven_days_ago
    )
    story_points_done_last_30d = sum(
        (t.story_points or 0) for t in done_tasks if _ensure_tz(t.updated_at) >= thirty_days_ago
    )

    # Cycle time: average hours from created_at to updated_at for done tasks
    cycle_times_hours = [
        (_ensure_tz(t.updated_at) - _ensure_tz(t.created_at)).total_seconds() / 3600.0
        for t in done_tasks
        if t.updated_at and t.created_at
    ]
    avg_cycle_time_hours = (
        round(sum(cycle_times_hours) / len(cycle_times_hours), 1)
        if cycle_times_hours
        else 0.0
    )

    velocity = {
        "tasks_done_last_7d": tasks_done_last_7d,
        "tasks_done_last_30d": tasks_done_last_30d,
        "story_points_done_last_7d": story_points_done_last_7d,
        "story_points_done_last_30d": story_points_done_last_30d,
        "avg_cycle_time_hours": avg_cycle_time_hours,
    }

    # ------------------------------------------------------------------
    # Sprint health
    # ------------------------------------------------------------------
    sprint_result = await db.execute(select(Sprint))
    all_sprints: list[Sprint] = sprint_result.scalars().all()

    active_sprint: Sprint | None = None
    for sprint in all_sprints:
        if sprint.start_date is None or sprint.end_date is None:
            continue
        start = _ensure_tz(sprint.start_date)
        end = _ensure_tz(sprint.end_date)
        if start <= now <= end:
            active_sprint = sprint
            break

    sprint_health: dict = {
        "active_sprint": None,
        "sprint_progress": 0,
        "tasks_in_sprint": 0,
        "done_in_sprint": 0,
    }

    if active_sprint:
        sprint_tasks = [t for t in all_tasks if str(t.sprint_id) == str(active_sprint.id)]
        tasks_in_sprint = len(sprint_tasks)
        done_in_sprint = sum(
            1 for t in sprint_tasks
            if (t.status.value if hasattr(t.status, "value") else t.status) == TaskStatus.DONE.value
        )
        sprint_progress = round(done_in_sprint / tasks_in_sprint * 100) if tasks_in_sprint > 0 else 0

        sprint_health = {
            "active_sprint": active_sprint.name,
            "sprint_progress": sprint_progress,
            "tasks_in_sprint": tasks_in_sprint,
            "done_in_sprint": done_in_sprint,
        }

    # ------------------------------------------------------------------
    # Agent activity
    # ------------------------------------------------------------------
    agent_result = await db.execute(select(AgentHeartbeat))
    all_agents: list[AgentHeartbeat] = agent_result.scalars().all()

    total_agents = len(all_agents)
    active_agents = 0
    for agent in all_agents:
        if agent.last_heartbeat:
            hb = _ensure_tz(agent.last_heartbeat)
            if (now - hb).total_seconds() < OFFLINE_THRESHOLD_SECONDS and agent.status != "offline":
                active_agents += 1

    chat_count_result = await db.execute(select(func.count()).select_from(ChatMessageModel))
    total_chat_messages: int = chat_count_result.scalar_one() or 0

    recent_agent_msgs_result = await db.execute(
        select(func.count())
        .select_from(ChatMessageModel)
        .where(
            ChatMessageModel.role == "agent",
            ChatMessageModel.created_at >= twenty_four_hours_ago,
        )
    )
    agent_messages_last_24h: int = recent_agent_msgs_result.scalar_one() or 0

    agent_activity = {
        "total_agents": total_agents,
        "active_agents": active_agents,
        "total_chat_messages": total_chat_messages,
        "agent_messages_last_24h": agent_messages_last_24h,
    }

    # ------------------------------------------------------------------
    # Brainstorm stats
    # ------------------------------------------------------------------
    session_count_result = await db.execute(
        select(func.count()).select_from(BrainstormSession)
    )
    total_sessions: int = session_count_result.scalar_one() or 0

    idea_count_result = await db.execute(
        select(func.count()).select_from(BrainstormIdea)
    )
    total_ideas: int = idea_count_result.scalar_one() or 0

    avg_ideas_per_session = (
        round(total_ideas / total_sessions, 1) if total_sessions > 0 else 0.0
    )

    brainstorm_stats = {
        "total_sessions": total_sessions,
        "total_ideas": total_ideas,
        "avg_ideas_per_session": avg_ideas_per_session,
    }

    # ------------------------------------------------------------------
    # Assemble response
    # ------------------------------------------------------------------
    return {
        "task_summary": task_summary,
        "velocity": velocity,
        "sprint_health": sprint_health,
        "agent_activity": agent_activity,
        "brainstorm_stats": brainstorm_stats,
    }
