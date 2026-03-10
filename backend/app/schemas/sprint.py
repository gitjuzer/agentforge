"""Pydantic schemas for Sprint models."""

from datetime import date, datetime
from typing import List
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SprintCreate(BaseModel):
    """Schema for creating a new sprint."""

    name: str = Field(..., min_length=1, max_length=255)
    goal: str = Field(..., min_length=1)
    start_date: date
    end_date: date


class SprintUpdate(BaseModel):
    """Schema for updating a sprint."""

    name: str | None = Field(None, min_length=1, max_length=255)
    goal: str | None = None
    status: str | None = None
    end_date: date | None = None


class SprintResponse(BaseModel):
    """Schema for sprint response."""

    id: UUID
    name: str
    goal: str
    start_date: date
    end_date: date
    status: str
    created_at: datetime
    updated_at: datetime
    task_count: int = 0
    completed_points: int = 0

    model_config = ConfigDict(from_attributes=True)


class SprintList(BaseModel):
    """Schema for sprint list response."""

    items: List[SprintResponse]
    total: int

    model_config = ConfigDict(from_attributes=True)
