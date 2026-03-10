"""Pydantic schemas for Memory models."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MemoryCreate(BaseModel):
    """Schema for creating a new memory entry."""

    memory_type: Literal["short_term", "long_term", "episodic", "semantic"]
    content: str = Field(..., min_length=1)
    relevance_score: float = Field(default=0.5, ge=0.0, le=1.0)


class MemoryResponse(BaseModel):
    """Schema for memory entry response."""

    id: UUID
    memory_type: str
    content: str
    relevance_score: float
    created_at: datetime
    accessed_at: datetime
    access_count: int

    model_config = ConfigDict(from_attributes=True)


class MemoryStats(BaseModel):
    """Schema for memory statistics."""

    total_entries: int
    by_type: dict[str, int]
    avg_relevance: float
    oldest_entry: datetime | None = None
    storage_efficiency: float = Field(ge=0.0, le=1.0)
