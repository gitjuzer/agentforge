"""
Sprint API router.

Endpoints:
  - POST   /              Create a sprint
  - GET    /              List sprints (with optional status filter)
  - GET    /{id}          Get a sprint with its tasks eagerly loaded
  - PATCH  /{id}          Update sprint metadata
  - POST   /{id}/start    Transition planning -> active
  - POST   /{id}/complete Transition active -> completed
  - GET    /{id}/metrics  Velocity and burndown metrics
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Annotated, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.security import get_current_user
from app.core.permissions import require_admin
from app.core.ws_manager import manager
from app.models.database import SprintStatus
from app.models.user import User
from app.services.task_service import (
    TaskService,
    SprintCreate,
    SprintUpdate,
    SprintResponse,
    SprintWithTasksResponse,
    SprintListResponse,
    SprintMetricsResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]
AdminUser = Annotated[User, Depends(require_admin)]


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

@router.get("/", response_model=SprintListResponse, summary="List sprints")
async def list_sprints(
    db: DBSession,
    current_user: CurrentUser,
    status: Optional[SprintStatus] = Query(
        None, description="Filter by sprint status"
    ),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> SprintListResponse:
    """Return all sprints, optionally filtered by lifecycle status."""
    service = TaskService(db)
    skip = (page - 1) * page_size
    sprints, total = await service.list_sprints(
        status=status, skip=skip, limit=page_size
    )
    return SprintListResponse(items=sprints, total=total, page=page, page_size=page_size)


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

@router.post(
    "/",
    response_model=SprintResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create sprint",
)
async def create_sprint(payload: SprintCreate, db: DBSession, admin: AdminUser) -> SprintResponse:
    """Create a new sprint in *planning* status."""
    service = TaskService(db)
    sprint = await service.create_sprint(payload)
    await manager.broadcast(json.dumps({
        "type": "sprint_update", "action": "created",
        "id": str(sprint.id), "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return sprint


# ---------------------------------------------------------------------------
# Get single (tasks eagerly loaded)
# ---------------------------------------------------------------------------

@router.get(
    "/{sprint_id}", response_model=SprintWithTasksResponse, summary="Get sprint"
)
async def get_sprint(sprint_id: UUID, db: DBSession, current_user: CurrentUser) -> SprintWithTasksResponse:
    """Fetch a sprint and all its associated tasks."""
    service = TaskService(db)
    sprint = await service.get_sprint_with_tasks(sprint_id)
    if sprint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found")
    return sprint


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

@router.patch("/{sprint_id}", response_model=SprintResponse, summary="Update sprint")
async def update_sprint(
    sprint_id: UUID, payload: SprintUpdate, db: DBSession, admin: AdminUser,
) -> SprintResponse:
    """Update mutable sprint fields (name, goal, dates)."""
    service = TaskService(db)
    sprint = await service.update_sprint(sprint_id, payload)
    if sprint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found")
    await manager.broadcast(json.dumps({
        "type": "sprint_update", "action": "updated",
        "id": str(sprint_id), "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return sprint


# ---------------------------------------------------------------------------
# Start sprint
# ---------------------------------------------------------------------------

@router.post(
    "/{sprint_id}/start", response_model=SprintResponse, summary="Start sprint"
)
async def start_sprint(sprint_id: UUID, db: DBSession, admin: AdminUser) -> SprintResponse:
    """
    Transition sprint from *planning* to *active*.

    Returns HTTP 422 if the sprint is not in planning status or has no tasks.
    """
    service = TaskService(db)
    try:
        sprint = await service.start_sprint(sprint_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )
    if sprint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found")
    await manager.broadcast(json.dumps({
        "type": "sprint_update", "action": "started",
        "id": str(sprint_id), "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return sprint


# ---------------------------------------------------------------------------
# Complete sprint
# ---------------------------------------------------------------------------

@router.post(
    "/{sprint_id}/complete",
    response_model=SprintResponse,
    summary="Complete sprint",
)
async def complete_sprint(sprint_id: UUID, db: DBSession, admin: AdminUser) -> SprintResponse:
    """
    Transition sprint from *active* to *completed*.

    Incomplete tasks remain attached; callers may carry them forward to the
    next sprint via the bulk-update endpoint.
    """
    service = TaskService(db)
    try:
        sprint = await service.complete_sprint(sprint_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )
    if sprint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found")
    await manager.broadcast(json.dumps({
        "type": "sprint_update", "action": "completed",
        "id": str(sprint_id), "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return sprint


# ---------------------------------------------------------------------------
# Metrics / velocity
# ---------------------------------------------------------------------------

@router.get(
    "/{sprint_id}/metrics",
    response_model=SprintMetricsResponse,
    summary="Get sprint metrics",
)
async def get_sprint_metrics(sprint_id: UUID, db: DBSession, current_user: CurrentUser) -> SprintMetricsResponse:
    """
    Return computed metrics for a sprint:

    - Total / completed / remaining story points
    - Velocity (story points completed per elapsed day)
    - Per-status task count breakdown
    - Ideal linear burndown series
    """
    service = TaskService(db)
    metrics = await service.get_sprint_metrics(sprint_id)
    if metrics is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found")
    return metrics
