"""
Skill scores API router.

Endpoints for managing and analyzing model skill assessments.
  - Get full skill matrix (model x skill)
  - Check for degraded skills
  - Trigger skill calibration
  - Get skills for a specific model
"""

from __future__ import annotations

import logging
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.models.database import SkillScore
from app.schemas.skill import SkillMatrixResponse, CalibrationRequest, CalibrationResult

logger = logging.getLogger(__name__)

router = APIRouter()

# Dependency alias for cleaner signatures
DBSession = Annotated[AsyncSession, Depends(get_db_session)]


# ---------------------------------------------------------------------------
# Response models
# ---------------------------------------------------------------------------

class DegradedSkill(BaseModel):
    """Response model for degraded skills."""

    model_name: str
    skill_name: str
    current_score: int
    confidence: float
    measured_at: str


class DegradedSkillsResponse(BaseModel):
    """Response model for skill degradation check."""

    total_skills: int
    degraded_count: int
    degraded_skills: list[DegradedSkill]


# ---------------------------------------------------------------------------
# Get full skill matrix
# ---------------------------------------------------------------------------

@router.get("/matrix", response_model=SkillMatrixResponse, summary="Get skill matrix")
async def get_skill_matrix(db: DBSession) -> SkillMatrixResponse:
    """
    Return a full skill matrix indexed by model and skill.

    Example response:
    {
      "matrix": {
        "opus": {"code_generation": 95, "reasoning": 98},
        "sonnet": {"code_generation": 85, "reasoning": 88}
      },
      "last_calibrated": "2026-03-03T..."
    }
    """
    stmt = select(SkillScore)
    result = await db.execute(stmt)
    scores = result.scalars().all()

    # Build matrix
    matrix: dict[str, dict[str, float]] = {}
    last_calibrated = None

    for score in scores:
        if score.model_name not in matrix:
            matrix[score.model_name] = {}
        matrix[score.model_name][score.skill_name] = float(score.score)
        if last_calibrated is None or score.measured_at > last_calibrated:
            last_calibrated = score.measured_at

    return SkillMatrixResponse(matrix=matrix, last_calibrated=last_calibrated)


# ---------------------------------------------------------------------------
# Check for degraded skills (must be before /{model_name} to avoid shadowing)
# ---------------------------------------------------------------------------

@router.get(
    "/degradation",
    response_model=DegradedSkillsResponse,
    summary="Check degraded skills",
)
async def check_degraded_skills(
    db: DBSession,
    threshold: int = 70,
) -> DegradedSkillsResponse:
    """
    Check which model skills have degraded below a threshold.

    By default, skills below 70 are considered degraded.
    """
    stmt = select(SkillScore).where(SkillScore.score < threshold)
    result = await db.execute(stmt)
    degraded = result.scalars().all()

    # Count total skills
    count_stmt = select(func.count(SkillScore.id))
    count_result = await db.execute(count_stmt)
    total_skills = count_result.scalar() or 0

    degraded_skills = [
        DegradedSkill(
            model_name=skill.model_name,
            skill_name=skill.skill_name,
            current_score=skill.score,
            confidence=skill.confidence,
            measured_at=skill.measured_at.isoformat() if skill.measured_at else "",
        )
        for skill in degraded
    ]

    return DegradedSkillsResponse(
        total_skills=total_skills,
        degraded_count=len(degraded_skills),
        degraded_skills=degraded_skills,
    )


# ---------------------------------------------------------------------------
# Trigger skill calibration
# ---------------------------------------------------------------------------

@router.post("/calibrate", response_model=CalibrationResult, summary="Calibrate skills")
async def calibrate_skills(
    payload: CalibrationRequest,
    db: DBSession,
) -> CalibrationResult:
    """
    Trigger skill calibration for one or more models.

    This is a placeholder endpoint that simulates calibration.
    In a real implementation, this would run actual benchmarks.
    """
    import time
    from datetime import datetime, timezone

    # In production, this would run actual calibration logic
    # For now, we simulate it by updating existing scores
    model_name = payload.model_name or "opus"

    # Get current skills for the model
    stmt = select(SkillScore).where(SkillScore.model_name == model_name)
    result = await db.execute(stmt)
    skills = result.scalars().all()

    if not skills:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No skills found for model '{model_name}' to calibrate",
        )

    # Simulate calibration by slightly adjusting scores
    results = {}
    start_time = time.time()

    for skill in skills:
        # Simulate re-measurement (in reality, would run tests)
        new_score = min(100, max(0, skill.score + (-2 if skill.score > 90 else 1)))
        skill.score = new_score
        skill.measured_at = datetime.now(timezone.utc)
        results[skill.skill_name] = float(new_score)

    db.add_all(skills)
    await db.commit()

    duration_ms = (time.time() - start_time) * 1000

    return CalibrationResult(
        model_name=model_name,
        results=results,
        duration_ms=duration_ms,
    )


# ---------------------------------------------------------------------------
# Get skills for specific model (catch-all path param — must be last)
# ---------------------------------------------------------------------------

@router.get(
    "/{model_name}",
    response_model=dict[str, int],
    summary="Get model skills",
)
async def get_model_skills(model_name: str, db: DBSession) -> dict[str, int]:
    """Fetch skill scores for a specific model."""
    stmt = select(SkillScore).where(SkillScore.model_name == model_name)
    result = await db.execute(stmt)
    skills = result.scalars().all()

    if not skills:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No skills found for model '{model_name}'",
        )

    return {skill.skill_name: skill.score for skill in skills}
