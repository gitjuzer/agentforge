"""
TaskService - business logic layer for tasks and sprints.

Responsibilities:
  - Full async CRUD via SQLAlchemy (UUID primary keys, TaskStatus enum)
  - Status-machine enforcement for task state transitions
  - Sprint lifecycle management (planning -> active -> completed)
  - Auto-decompose task description into subtasks (LLM placeholder)
  - Story-point estimation (LLM placeholder)
  - Sprint velocity and burndown metric calculation

Service-layer Pydantic schemas that are not already in ``app.schemas.*`` are
defined here so that API routers can import them without circular dependencies.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field
from sqlalchemy import func, select, update as sa_update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.database import Sprint, SprintStatus, Task, TaskStatus
from app.schemas.task import TaskCreate, TaskResponse, TaskUpdate, TaskList

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# State machine
# ---------------------------------------------------------------------------

VALID_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.BACKLOG:     {TaskStatus.TODO, TaskStatus.IN_PROGRESS},
    TaskStatus.TODO:        {TaskStatus.IN_PROGRESS, TaskStatus.BACKLOG},
    TaskStatus.IN_PROGRESS: {TaskStatus.REVIEW, TaskStatus.TODO, TaskStatus.BACKLOG},
    TaskStatus.REVIEW:      {TaskStatus.DONE, TaskStatus.IN_PROGRESS},
    TaskStatus.DONE:        {TaskStatus.TODO, TaskStatus.IN_PROGRESS},
}


# ---------------------------------------------------------------------------
# Service-layer schemas
# ---------------------------------------------------------------------------

class TaskStatusMove(BaseModel):
    new_status: TaskStatus


class TaskSprintAssign(BaseModel):
    sprint_id: Optional[UUID] = None


class TaskBulkUpdate(BaseModel):
    task_ids: list[UUID]
    updates: TaskUpdate


class TaskBulkUpdateResponse(BaseModel):
    updated_count: int
    updated_ids: list[UUID]
    not_found_ids: list[UUID]


class SprintCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    goal: Optional[str] = None
    start_date: datetime
    end_date: datetime


class SprintUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    goal: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class SprintResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    name: str
    goal: Optional[str]
    start_date: datetime
    end_date: datetime
    status: SprintStatus
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class SprintWithTasksResponse(SprintResponse):
    tasks: list[TaskResponse] = []


class SprintListResponse(BaseModel):
    items: list[SprintResponse]
    total: int
    page: int
    page_size: int


class SprintMetricsResponse(BaseModel):
    sprint_id: UUID
    total_story_points: int
    completed_story_points: int
    remaining_story_points: int
    velocity: Optional[float]        # story points per elapsed day
    days_elapsed: int
    task_status_breakdown: dict[str, int]
    burndown: list[dict]             # [{"day": int, "ideal_remaining": float}]


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------

class TaskService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # -----------------------------------------------------------------------
    # Task CRUD
    # -----------------------------------------------------------------------

    async def list_tasks(
        self,
        status: Optional[TaskStatus] = None,
        sprint_id: Optional[UUID] = None,
        assignee: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[TaskResponse], int]:
        """Return (page, total_count) respecting optional filters."""
        stmt = select(Task)
        count_stmt = select(func.count()).select_from(Task)

        if status is not None:
            stmt = stmt.where(Task.status == status)
            count_stmt = count_stmt.where(Task.status == status)
        if sprint_id is not None:
            stmt = stmt.where(Task.sprint_id == sprint_id)
            count_stmt = count_stmt.where(Task.sprint_id == sprint_id)
        if assignee is not None:
            stmt = stmt.where(Task.assignee == assignee)
            count_stmt = count_stmt.where(Task.assignee == assignee)

        total: int = (await self.db.execute(count_stmt)).scalar_one()
        result = await self.db.execute(
            stmt.offset(skip).limit(limit).order_by(Task.created_at.desc())
        )
        tasks = result.scalars().all()
        responses = [TaskResponse.model_validate(t) for t in tasks]
        await self._enrich_list(responses)
        return responses, total

    async def _enrich_with_subtask_counts(self, resp: TaskResponse) -> TaskResponse:
        """Add subtask_total and subtask_done counts to a task response."""
        result = await self.db.execute(
            select(Task.status).where(Task.parent_id == resp.id)
        )
        statuses = result.scalars().all()
        if statuses:
            resp.subtask_total = len(statuses)
            resp.subtask_done = sum(1 for s in statuses if s == TaskStatus.DONE)
        return resp

    async def _enrich_list(self, responses: list[TaskResponse]) -> list[TaskResponse]:
        """Enrich a list of task responses with subtask counts."""
        for r in responses:
            await self._enrich_with_subtask_counts(r)
        return responses

    async def get_task(self, task_id: UUID) -> Optional[TaskResponse]:
        result = await self.db.execute(select(Task).where(Task.id == task_id))
        task = result.scalar_one_or_none()
        if task is None:
            return None
        resp = TaskResponse.model_validate(task)
        return await self._enrich_with_subtask_counts(resp)

    async def get_subtasks(self, parent_id: UUID) -> list[TaskResponse]:
        result = await self.db.execute(
            select(Task).where(Task.parent_id == parent_id)
        )
        return [TaskResponse.model_validate(t) for t in result.scalars().all()]

    async def create_task(self, payload: TaskCreate) -> TaskResponse:
        """
        Persist a new task.

        Story points are auto-estimated when not provided by the caller.
        When ``auto_decompose`` is present and truthy the description is
        broken into subtasks (LLM placeholder).
        """
        story_points = payload.story_points
        if story_points is None:
            story_points = await self._estimate_story_points(
                payload.description or payload.title
            )

        task = Task(
            id=uuid4(),
            title=payload.title,
            description=payload.description,
            status=TaskStatus.BACKLOG,
            priority=payload.priority,
            story_points=story_points,
            assignee=payload.assignee,
            sprint_id=payload.sprint_id,
            parent_id=payload.parent_id,
        )
        self.db.add(task)
        await self.db.flush()  # Populate task.id before subtask creation.

        if getattr(payload, "auto_decompose", False):
            await self._auto_decompose(task)

        await self.db.commit()
        await self.db.refresh(task)
        return TaskResponse.model_validate(task)

    async def update_task(self, task_id: UUID, payload: TaskUpdate) -> Optional[TaskResponse]:
        result = await self.db.execute(select(Task).where(Task.id == task_id))
        task = result.scalar_one_or_none()
        if task is None:
            return None

        for field, value in payload.model_dump(exclude_unset=True).items():
            # Convert string status values to the TaskStatus enum when needed.
            if field == "status" and isinstance(value, str):
                value = TaskStatus(value)
            setattr(task, field, value)

        await self.db.commit()
        await self.db.refresh(task)
        return TaskResponse.model_validate(task)

    async def delete_task(self, task_id: UUID) -> bool:
        result = await self.db.execute(select(Task).where(Task.id == task_id))
        task = result.scalar_one_or_none()
        if task is None:
            return False
        await self.db.delete(task)
        await self.db.commit()
        return True

    # -----------------------------------------------------------------------
    # Status transition
    # -----------------------------------------------------------------------

    async def move_task_status(
        self, task_id: UUID, new_status: TaskStatus
    ) -> Optional[TaskResponse]:
        result = await self.db.execute(select(Task).where(Task.id == task_id))
        task = result.scalar_one_or_none()
        if task is None:
            return None

        allowed = VALID_TRANSITIONS.get(task.status, set())
        if new_status not in allowed:
            raise ValueError(
                f"Invalid transition '{task.status.value}' -> '{new_status.value}'. "
                f"Allowed: {', '.join(s.value for s in sorted(allowed, key=lambda s: s.value)) or 'none'}"
            )

        task.status = new_status
        await self.db.commit()
        await self.db.refresh(task)
        return TaskResponse.model_validate(task)

    # -----------------------------------------------------------------------
    # Sprint assignment
    # -----------------------------------------------------------------------

    async def assign_task_to_sprint(
        self, task_id: UUID, sprint_id: Optional[UUID]
    ) -> Optional[TaskResponse]:
        result = await self.db.execute(select(Task).where(Task.id == task_id))
        task = result.scalar_one_or_none()
        if task is None:
            return None

        if sprint_id is not None:
            sprint_result = await self.db.execute(
                select(Sprint).where(Sprint.id == sprint_id)
            )
            if sprint_result.scalar_one_or_none() is None:
                raise LookupError(f"Sprint {sprint_id} not found")

        task.sprint_id = sprint_id
        await self.db.commit()
        await self.db.refresh(task)
        return TaskResponse.model_validate(task)

    # -----------------------------------------------------------------------
    # Bulk update
    # -----------------------------------------------------------------------

    async def bulk_update_tasks(
        self, task_ids: list[UUID], updates: TaskUpdate
    ) -> TaskBulkUpdateResponse:
        update_data = updates.model_dump(exclude_unset=True)
        if not update_data:
            return TaskBulkUpdateResponse(
                updated_count=0, not_found_ids=[], updated_ids=[]
            )

        # Coerce status string to enum if present.
        if "status" in update_data and isinstance(update_data["status"], str):
            update_data["status"] = TaskStatus(update_data["status"])

        result = await self.db.execute(
            select(Task.id).where(Task.id.in_(task_ids))
        )
        found_ids: list[UUID] = [row[0] for row in result.all()]
        not_found = [tid for tid in task_ids if tid not in found_ids]

        if found_ids:
            await self.db.execute(
                sa_update(Task).where(Task.id.in_(found_ids)).values(**update_data)
            )
            await self.db.commit()

        return TaskBulkUpdateResponse(
            updated_count=len(found_ids),
            updated_ids=found_ids,
            not_found_ids=not_found,
        )

    # -----------------------------------------------------------------------
    # Sprint CRUD
    # -----------------------------------------------------------------------

    async def list_sprints(
        self,
        status: Optional[SprintStatus] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[SprintResponse], int]:
        stmt = select(Sprint)
        count_stmt = select(func.count()).select_from(Sprint)

        if status is not None:
            stmt = stmt.where(Sprint.status == status)
            count_stmt = count_stmt.where(Sprint.status == status)

        total: int = (await self.db.execute(count_stmt)).scalar_one()
        result = await self.db.execute(
            stmt.offset(skip).limit(limit).order_by(Sprint.start_date.desc())
        )
        sprints = result.scalars().all()
        return [SprintResponse.model_validate(s) for s in sprints], total

    async def create_sprint(self, payload: SprintCreate) -> SprintResponse:
        sprint = Sprint(
            id=uuid4(),
            name=payload.name,
            goal=payload.goal,
            start_date=payload.start_date,
            end_date=payload.end_date,
            status=SprintStatus.PLANNING,
        )
        self.db.add(sprint)
        await self.db.commit()
        await self.db.refresh(sprint)
        return SprintResponse.model_validate(sprint)

    async def get_sprint_with_tasks(self, sprint_id: UUID) -> Optional[SprintWithTasksResponse]:
        result = await self.db.execute(
            select(Sprint)
            .options(selectinload(Sprint.tasks))
            .where(Sprint.id == sprint_id)
        )
        sprint = result.scalar_one_or_none()
        return None if sprint is None else SprintWithTasksResponse.model_validate(sprint)

    async def update_sprint(
        self, sprint_id: UUID, payload: SprintUpdate
    ) -> Optional[SprintResponse]:
        result = await self.db.execute(select(Sprint).where(Sprint.id == sprint_id))
        sprint = result.scalar_one_or_none()
        if sprint is None:
            return None

        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(sprint, field, value)

        await self.db.commit()
        await self.db.refresh(sprint)
        return SprintResponse.model_validate(sprint)

    async def start_sprint(self, sprint_id: UUID) -> Optional[SprintResponse]:
        result = await self.db.execute(
            select(Sprint)
            .options(selectinload(Sprint.tasks))
            .where(Sprint.id == sprint_id)
        )
        sprint = result.scalar_one_or_none()
        if sprint is None:
            return None

        if sprint.status != SprintStatus.PLANNING:
            raise ValueError(
                f"Sprint must be in 'planning' status to start (current: '{sprint.status.value}')"
            )
        if not sprint.tasks:
            raise ValueError("Cannot start a sprint that has no tasks assigned to it")

        sprint.status = SprintStatus.ACTIVE
        await self.db.commit()
        await self.db.refresh(sprint)
        return SprintResponse.model_validate(sprint)

    async def complete_sprint(self, sprint_id: UUID) -> Optional[SprintResponse]:
        result = await self.db.execute(select(Sprint).where(Sprint.id == sprint_id))
        sprint = result.scalar_one_or_none()
        if sprint is None:
            return None

        if sprint.status != SprintStatus.ACTIVE:
            raise ValueError(
                f"Sprint must be 'active' to complete (current: '{sprint.status.value}')"
            )

        sprint.status = SprintStatus.COMPLETED
        await self.db.commit()
        await self.db.refresh(sprint)
        return SprintResponse.model_validate(sprint)

    # -----------------------------------------------------------------------
    # Metrics
    # -----------------------------------------------------------------------

    async def get_sprint_metrics(self, sprint_id: UUID) -> Optional[SprintMetricsResponse]:
        result = await self.db.execute(
            select(Sprint)
            .options(selectinload(Sprint.tasks))
            .where(Sprint.id == sprint_id)
        )
        sprint = result.scalar_one_or_none()
        if sprint is None:
            return None

        tasks = sprint.tasks or []
        total_points = sum(t.story_points or 0 for t in tasks)
        completed_points = sum(
            t.story_points or 0 for t in tasks if t.status == TaskStatus.DONE
        )
        remaining_points = total_points - completed_points

        # Velocity: points completed per elapsed day.
        velocity: Optional[float] = None
        days_elapsed = 0
        if sprint.start_date:
            today = date.today()
            start_d = (
                sprint.start_date.date()
                if isinstance(sprint.start_date, datetime)
                else sprint.start_date
            )
            days_elapsed = max((today - start_d).days, 1)
            velocity = round(completed_points / days_elapsed, 2)

        # Status breakdown.
        status_counts: dict[str, int] = {s.value: 0 for s in TaskStatus}
        for task in tasks:
            key = task.status.value if isinstance(task.status, TaskStatus) else task.status
            if key in status_counts:
                status_counts[key] += 1

        # Ideal linear burndown series.
        burndown: list[dict] = []
        if sprint.start_date and sprint.end_date:
            start_d = (
                sprint.start_date.date()
                if isinstance(sprint.start_date, datetime)
                else sprint.start_date
            )
            end_d = (
                sprint.end_date.date()
                if isinstance(sprint.end_date, datetime)
                else sprint.end_date
            )
            total_days = max((end_d - start_d).days, 1)
            for day_offset in range(total_days + 1):
                ideal = round(total_points * (1 - day_offset / total_days), 1)
                burndown.append({"day": day_offset, "ideal_remaining": ideal})

        return SprintMetricsResponse(
            sprint_id=sprint_id,
            total_story_points=total_points,
            completed_story_points=completed_points,
            remaining_story_points=remaining_points,
            velocity=velocity,
            days_elapsed=days_elapsed,
            task_status_breakdown=status_counts,
            burndown=burndown,
        )

    # -----------------------------------------------------------------------
    # Public helper: standalone velocity
    # -----------------------------------------------------------------------

    async def calculate_sprint_velocity(self, sprint_id: UUID) -> float:
        """
        Return story points completed per elapsed day for the given sprint.

        Useful for model-selection services estimating future sprint capacity.
        Returns ``0.0`` when the sprint is not found.
        """
        metrics = await self.get_sprint_metrics(sprint_id)
        return metrics.velocity or 0.0 if metrics else 0.0

    # -----------------------------------------------------------------------
    # LLM placeholders
    # -----------------------------------------------------------------------

    async def _estimate_story_points(self, text: str) -> int:
        """
        Heuristic story-point estimator (placeholder for a real LLM call).

        A production implementation would send ``text`` to the configured LLM
        with a structured prompt requesting a Fibonacci-scale integer estimate.
        This fallback uses word count so the service is fully testable without
        a live API key.
        """
        word_count = len((text or "").split())
        if word_count < 10:
            return 1
        if word_count < 30:
            return 2
        if word_count < 60:
            return 3
        if word_count < 100:
            return 5
        return 8

    async def _auto_decompose(self, parent: Task) -> list[Task]:
        """
        Decompose a parent task into subtasks (placeholder for LLM call).

        A production implementation would call the LLM, parse a structured list
        of subtask descriptions, and persist each with ``parent_id`` set.  Here
        we create two generic subtasks so the data model is exercised in
        integration tests without a live API key.
        """
        subtask_configs = [
            f"[Research] {parent.title}",
            f"[Implement] {parent.title}",
        ]
        subtasks: list[Task] = []
        for title_str in subtask_configs:
            subtask = Task(
                id=uuid4(),
                title=title_str,
                description=f"Auto-generated subtask of task {parent.id}",
                status=TaskStatus.BACKLOG,
                priority=parent.priority,
                story_points=1,
                sprint_id=parent.sprint_id,
                assignee=parent.assignee,
                parent_id=parent.id,
            )
            self.db.add(subtask)
            subtasks.append(subtask)

        logger.info("Auto-decomposed task %s into %d subtasks", parent.id, len(subtasks))
        return subtasks
