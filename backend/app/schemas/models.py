from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ModelProfileResponse(BaseModel):
    """Schema for model profile response."""

    id: int
    model_name: str
    task_type: str
    success_rate: float = Field(ge=0.0, le=1.0)
    avg_latency_ms: float
    avg_cost: float
    total_tasks: int
    last_calibrated: datetime

    class Config:
        from_attributes = True


class SkillScoreResponse(BaseModel):
    """Schema for skill score response."""

    id: int
    model_name: str
    skill_name: str
    score: int = Field(ge=0, le=100)
    confidence: float = Field(ge=0.0, le=1.0)
    measured_at: datetime

    class Config:
        from_attributes = True


class ExecutionLogResponse(BaseModel):
    """Schema for execution log response."""

    id: int
    task_id: Optional[int]
    model_used: str
    prompt_tokens: int
    completion_tokens: int
    cost: float
    latency_ms: float
    success: int
    error_message: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
