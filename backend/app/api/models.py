"""
Model profiles API router.

Endpoints for managing and comparing model performance across different tasks.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func, cast, Date
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.models.database import ModelProfile, ExecutionLog
from app.schemas.models import ModelProfileResponse

logger = logging.getLogger(__name__)

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("/metrics", summary="Aggregated model metrics for dashboard")
async def model_metrics(db: DBSession) -> dict:
    """Return aggregated metrics per model from model_profiles and execution_logs."""
    # Get model profiles
    stmt = select(ModelProfile)
    result = await db.execute(stmt)
    profiles = result.scalars().all()

    # Aggregate profiles per model (there can be multiple task_types per model)
    model_data: dict = {}
    for p in profiles:
        name = p.model_name
        if name not in model_data:
            model_data[name] = {
                "model": name,
                "totalTasks": 0,
                "successRate": 0.0,
                "avgLatencyMs": 0.0,
                "totalCost": 0.0,
                "profileCount": 0,
            }
        md = model_data[name]
        md["totalTasks"] += p.total_tasks
        md["successRate"] += p.success_rate
        md["avgLatencyMs"] += p.avg_latency_ms
        md["totalCost"] += p.avg_cost * p.total_tasks
        md["profileCount"] += 1

    # Average out rates
    for md in model_data.values():
        if md["profileCount"] > 0:
            md["successRate"] = round(md["successRate"] / md["profileCount"] * 100, 1)
            md["avgLatencyMs"] = round(md["avgLatencyMs"] / md["profileCount"])
        md["totalCost"] = round(md["totalCost"], 2)
        del md["profileCount"]

    # Get total tokens from execution_logs
    stmt2 = select(
        ExecutionLog.model_used,
        func.sum(ExecutionLog.prompt_tokens + ExecutionLog.completion_tokens).label("total_tokens"),
    ).group_by(ExecutionLog.model_used)
    result2 = await db.execute(stmt2)
    for row in result2.all():
        name = row.model_used
        if name in model_data:
            model_data[name]["totalTokens"] = row.total_tokens or 0
        else:
            model_data[name] = {
                "model": name,
                "totalTasks": 0,
                "successRate": 0.0,
                "avgLatencyMs": 0,
                "totalCost": 0.0,
                "totalTokens": row.total_tokens or 0,
            }

    # Ensure totalTokens exists for all
    for md in model_data.values():
        md.setdefault("totalTokens", 0)

    # Cost history from execution_logs grouped by date and model
    stmt3 = select(
        func.date(ExecutionLog.created_at).label("day"),
        ExecutionLog.model_used,
        func.sum(ExecutionLog.cost).label("cost"),
    ).group_by("day", ExecutionLog.model_used).order_by("day")
    result3 = await db.execute(stmt3)
    cost_by_day: dict = {}
    for row in result3.all():
        day = str(row.day)
        if day not in cost_by_day:
            cost_by_day[day] = {"date": day, "opus": 0.0, "sonnet": 0.0, "haiku": 0.0}
        model_key = row.model_used
        if model_key in cost_by_day[day]:
            cost_by_day[day][model_key] = round(row.cost or 0, 4)

    return {
        "models": list(model_data.values()),
        "costHistory": list(cost_by_day.values()),
    }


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
