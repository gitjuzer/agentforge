"""
Task API router.

Provides full CRUD for tasks plus convenience endpoints:
  - Move task status  (POST /{id}/move)
  - Assign task to a sprint  (POST /{id}/assign-sprint)
  - Bulk update tasks  (POST /bulk-update)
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
from app.core.permissions import require_admin, require_developer_or_admin, check_task_permission
from app.core.ws_manager import manager
from app.models.database import TaskStatus
from app.models.user import User
from app.schemas.task import (
    TaskCreate,
    TaskUpdate,
    TaskResponse,
    TaskList,
)
from app.services.task_service import (
    TaskService,
    TaskStatusMove,
    TaskSprintAssign,
    TaskBulkUpdate,
    TaskBulkUpdateResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# Typed dependency alias for cleaner function signatures.
DBSession = Annotated[AsyncSession, Depends(get_db_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]


# ---------------------------------------------------------------------------
# List / search
# ---------------------------------------------------------------------------

@router.get("/", response_model=TaskList, summary="List tasks")
async def list_tasks(
    db: DBSession,
    current_user: CurrentUser,
    status: Optional[TaskStatus] = Query(None, description="Filter by task status"),
    sprint_id: Optional[UUID] = Query(None, description="Filter by sprint UUID"),
    assignee: Optional[str] = Query(None, description="Filter by assignee identifier"),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(50, ge=1, le=200, description="Items per page"),
) -> TaskList:
    """Return a paginated, optionally-filtered list of tasks."""
    service = TaskService(db)
    skip = (page - 1) * page_size
    tasks, total = await service.list_tasks(
        status=status,
        sprint_id=sprint_id,
        assignee=assignee,
        skip=skip,
        limit=page_size,
    )
    return TaskList(items=tasks, total=total, page=page, page_size=page_size)


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

@router.post(
    "/",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create task",
)
async def create_task(
    payload: TaskCreate,
    db: DBSession,
    current_user: Annotated[User, Depends(require_developer_or_admin)],
) -> TaskResponse:
    """
    Create a new task.

    When ``auto_decompose`` is set on the payload the service will attempt to
    break the description into subtasks using the configured LLM (currently a
    fast heuristic placeholder).
    """
    service = TaskService(db)
    task = await service.create_task(payload)
    await manager.broadcast(json.dumps({
        "type": "task_update", "action": "created",
        "id": str(task.id), "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return task


# ---------------------------------------------------------------------------
# Bulk update
# ---------------------------------------------------------------------------

@router.post(
    "/bulk-update",
    response_model=TaskBulkUpdateResponse,
    summary="Bulk update tasks",
)
async def bulk_update_tasks(
    payload: TaskBulkUpdate, db: DBSession,
    current_user: Annotated[User, Depends(require_admin)],
) -> TaskBulkUpdateResponse:
    """
    Apply the same partial update to multiple tasks in a single request.

    Returns a summary with the count of updated tasks and any IDs not found.
    """
    service = TaskService(db)
    result = await service.bulk_update_tasks(payload.task_ids, payload.updates)
    await manager.broadcast(json.dumps({
        "type": "task_update", "action": "bulk_updated",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return result


# ---------------------------------------------------------------------------
# Get single
# ---------------------------------------------------------------------------

@router.get("/{task_id}", response_model=TaskResponse, summary="Get task")
async def get_task(task_id: UUID, db: DBSession, current_user: CurrentUser) -> TaskResponse:
    """Fetch a single task by its UUID."""
    service = TaskService(db)
    task = await service.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


@router.get("/{task_id}/subtasks", response_model=list[TaskResponse], summary="Get subtasks")
async def get_subtasks(task_id: UUID, db: DBSession, current_user: CurrentUser) -> list[TaskResponse]:
    """Fetch all subtasks of a parent task."""
    service = TaskService(db)
    subtasks = await service.get_subtasks(task_id)
    return subtasks


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

@router.patch("/{task_id}", response_model=TaskResponse, summary="Update task")
async def update_task(task_id: UUID, payload: TaskUpdate, db: DBSession, current_user: CurrentUser) -> TaskResponse:
    """Partially update a task. Only fields explicitly provided are modified."""
    service = TaskService(db)
    existing = await service.get_task(task_id)
    if existing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    check_task_permission(current_user, existing.assignee, "update")
    task = await service.update_task(task_id, payload)
    await manager.broadcast(json.dumps({
        "type": "task_update", "action": "updated",
        "id": str(task_id), "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return task


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete task",
)
async def delete_task(task_id: UUID, db: DBSession, current_user: CurrentUser) -> None:
    """Permanently delete a task by its UUID."""
    service = TaskService(db)
    existing = await service.get_task(task_id)
    if existing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    check_task_permission(current_user, existing.assignee, "delete")
    await service.delete_task(task_id)
    await manager.broadcast(json.dumps({
        "type": "task_update", "action": "deleted",
        "id": str(task_id), "timestamp": datetime.now(timezone.utc).isoformat(),
    }))


# ---------------------------------------------------------------------------
# Move status
# ---------------------------------------------------------------------------

@router.post("/{task_id}/move", response_model=TaskResponse, summary="Move task status")
async def move_task_status(
    task_id: UUID, payload: TaskStatusMove, db: DBSession, current_user: CurrentUser,
) -> TaskResponse:
    """
    Transition a task to a new status.

    Valid transitions:
      backlog / todo  ->  in_progress
      in_progress     ->  review | todo | backlog
      review          ->  done | in_progress

    Invalid or illegal transitions return HTTP 422.
    """
    service = TaskService(db)
    try:
        task = await service.move_task_status(task_id, payload.new_status)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    await manager.broadcast(json.dumps({
        "type": "task_update", "action": "moved",
        "id": str(task_id), "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return task


# ---------------------------------------------------------------------------
# Assign to sprint
# ---------------------------------------------------------------------------

@router.post(
    "/{task_id}/assign-sprint",
    response_model=TaskResponse,
    summary="Assign task to sprint",
)
async def assign_to_sprint(
    task_id: UUID, payload: TaskSprintAssign, db: DBSession,
    current_user: Annotated[User, Depends(require_developer_or_admin)],
) -> TaskResponse:
    """
    Assign (or unassign when ``sprint_id`` is ``null``) a task to a sprint.

    Returns HTTP 404 when either the task or the target sprint does not exist.
    """
    service = TaskService(db)
    try:
        task = await service.assign_task_to_sprint(task_id, payload.sprint_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    await manager.broadcast(json.dumps({
        "type": "task_update", "action": "updated",
        "id": str(task_id), "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
    return task
