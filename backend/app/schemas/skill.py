"""Pydantic schemas for Skill models."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class SkillScoreCreate(BaseModel):
    """Schema for creating a skill score."""

    model_name: str = Field(..., min_length=1, max_length=50)
    skill_name: str = Field(..., min_length=1, max_length=100)
    score: float = Field(..., ge=0.0, le=100.0)
    confidence: float = Field(..., ge=0.0, le=1.0)


class SkillMatrixResponse(BaseModel):
    """Schema for skill matrix response."""

    matrix: dict[str, dict[str, float]]
    last_calibrated: Optional[datetime] = None


class CalibrationRequest(BaseModel):
    """Schema for calibration request."""

    model_name: str | None = None
    skills: list[str] | None = None


class CalibrationResult(BaseModel):
    """Schema for calibration result."""

    model_name: str
    results: dict[str, float]
    duration_ms: float = Field(..., ge=0.0)
