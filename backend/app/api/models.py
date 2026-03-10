"""
Model profiles API router.

Endpoints for managing and comparing model performance across different tasks.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.models.database import ModelProfile, ExecutionLog
from app.schemas.models import ModelProfileResponse

logger = logging.getLogger(__name__)

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("/", response_model=list[ModelProfileResponse], summary="List model profiles")
async def list_models(db: DBSession) -> list[ModelProfileResponse]:
    """Return all model profiles."""
    stmt = select(ModelProfile)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/comparison", response_model=list[ModelProfileResponse], summary="Compare all models")
async def compare_models(db: DBSession) -> list[ModelProfileResponse]:
    """Return all model profiles sorted by success rate for comparison."""
    stmt = select(ModelProfile).order_by(ModelProfile.success_rate.desc())
    result = await db.execute(stmt)
    models = result.scalars().all()
    if not models:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No model profiles found")
    return models


@router.get("/{model_name}", response_model=ModelProfileResponse, summary="Get model profile")
async def get_model(model_name: str, db: DBSession) -> ModelProfileResponse:
    """Fetch a specific model profile by name."""
    stmt = select(ModelProfile).where(ModelProfile.model_name == model_name)
    result = await db.execute(stmt)
    model = result.scalar_one_or_none()
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Model '{model_name}' not found")
    return model


@router.get("/{model_name}/history", response_model=list[dict], summary="Get model execution history")
async def get_model_history(model_name: str, db: DBSession) -> list[dict]:
    """Fetch execution history (logs) for a specific model."""
    stmt = select(ExecutionLog).where(ExecutionLog.model_used == model_name)
    result = await db.execute(stmt)
    logs = result.scalars().all()
    if not logs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No history for model '{model_name}'")
    return [
        {
            "id": log.id,
            "task_id": log.task_id,
            "model_used": log.model_used,
            "prompt_tokens": log.prompt_tokens,
            "completion_tokens": log.completion_tokens,
            "cost": log.cost,
            "latency_ms": log.latency_ms,
            "success": log.success,
            "error_message": log.error_message,
            "created_at": log.created_at,
        }
        for log in logs
    ]
