from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    priority: int = Field(default=3, ge=1, le=5)
    story_points: int | None = None
    sprint_id: UUID | None = None
    assignee: str | None = None
    parent_id: UUID | None = None


class TaskUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None
    status: str | None = Field(None, pattern="^(backlog|todo|in_progress|review|done)$")
    priority: int | None = Field(None, ge=1, le=5)
    story_points: int | None = None
    sprint_id: UUID | None = None
    assignee: str | None = None
    model_used: str | None = None


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: str | None
    status: str
    priority: int
    story_points: int | None
    sprint_id: UUID | None
    parent_id: UUID | None
    assignee: str | None
    model_used: str | None
    created_at: datetime
    updated_at: datetime


class TaskList(BaseModel):
    items: list[TaskResponse]
    total: int
    page: int = 1
    page_size: int = 50
