"""
Settings API router.

Provides two endpoints for reading and writing application settings stored
as a single JSON blob in the `app_settings` table.

  GET  /  — returns current settings (any authenticated user)
  PUT  /  — saves settings (admin only)
"""

from __future__ import annotations

import json
import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.permissions import require_admin
from app.core.security import get_current_user
from app.models.settings import AppSettings
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter()

# Typed dependency aliases
DBSession = Annotated[AsyncSession, Depends(get_db_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]

_SETTINGS_KEY = "app_config"

_DEFAULT_SETTINGS: dict[str, Any] = {
    "modelConfigs": [
        {"model": "opus",   "enabled": True, "maxCostPerTask": 1.00,  "maxTokens": 100000},
        {"model": "sonnet", "enabled": True, "maxCostPerTask": 0.25,  "maxTokens": 200000},
        {"model": "haiku",  "enabled": True, "maxCostPerTask": 0.05,  "maxTokens": 200000},
        {"model": "auto",   "enabled": True, "maxCostPerTask": 0.50,  "maxTokens": 200000},
    ],
    "memoryPolicy": {
        "workingMemoryTtlHours": 24,
        "episodicMemoryMaxEntries": 500,
        "semanticMemoryEnabled": True,
        "autoConsolidation": True,
    },
    "approvalGate": {
        "requireApprovalAboveCost": 0.50,
        "requireApprovalForDeploy": True,
        "requireApprovalForExternal": True,
        "autoApproveKnownPatterns": False,
    },
}


# ---------------------------------------------------------------------------
# GET /
# ---------------------------------------------------------------------------

@router.get("/", summary="Get app settings")
async def get_settings(
    db: DBSession,
    current_user: CurrentUser,
) -> dict[str, Any]:
    """Return the current application settings.

    If no settings row exists in the database the defaults are returned
    without persisting them.
    """
    result = await db.execute(
        select(AppSettings).where(AppSettings.key == _SETTINGS_KEY)
    )
    row = result.scalar_one_or_none()
    if row is None:
        return _DEFAULT_SETTINGS
    try:
        return json.loads(row.value)
    except json.JSONDecodeError:
        logger.warning("Corrupt settings value in DB; returning defaults.")
        return _DEFAULT_SETTINGS


# ---------------------------------------------------------------------------
# PUT /
# ---------------------------------------------------------------------------

@router.put("/", summary="Save app settings")
async def save_settings(
    payload: dict[str, Any],
    db: DBSession,
    current_user: Annotated[User, Depends(require_admin)],
) -> dict[str, Any]:
    """Persist application settings.  Admin only.

    The entire settings object is replaced with the provided payload.
    """
    result = await db.execute(
        select(AppSettings).where(AppSettings.key == _SETTINGS_KEY)
    )
    row = result.scalar_one_or_none()

    serialized = json.dumps(payload)

    if row is None:
        db.add(AppSettings(key=_SETTINGS_KEY, value=serialized))
    else:
        row.value = serialized

    await db.commit()
    logger.info("App settings updated by user %s", current_user.email)
    return payload
