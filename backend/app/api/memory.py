"""
Memory management API router.

Endpoints for managing agent memory across different types (short-term, long-term, etc.).
  - List memory entries with optional type filtering
  - Store new memory entries
  - Forget (delete) memory entries
  - Get memory statistics
  - Search memory by query
"""

from __future__ import annotations

import logging
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.permissions import require_admin
from app.core.security import get_current_user
from app.models.database import MemoryEntry
from app.models.user import User
from app.schemas.memory import MemoryCreate, MemoryResponse, MemoryStats

logger = logging.getLogger(__name__)

router = APIRouter()

# Dependency alias for cleaner signatures
DBSession = Annotated[AsyncSession, Depends(get_db_session)]


# ---------------------------------------------------------------------------
# Request/Response models
# ---------------------------------------------------------------------------

class MemorySearchRequest(BaseModel):
    """Request model for memory search."""

    query: str
    memory_type: Optional[str] = None
    top_k: int = 5


# ---------------------------------------------------------------------------
# List memory entries
# ---------------------------------------------------------------------------

@router.get("/", response_model=list[MemoryResponse], summary="List memory entries")
async def list_memory(
    db: DBSession,
    memory_type: Optional[str] = Query(None, description="Filter by memory type"),
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(50, ge=1, le=200, description="Page size"),
) -> list[MemoryResponse]:
    """
    Return memory entries, optionally filtered by type.

    Supported types: short_term, long_term, episodic, semantic
    """
    stmt = select(MemoryEntry)

    if memory_type:
        stmt = stmt.where(MemoryEntry.memory_type == memory_type)

    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    entries = result.scalars().all()
    return entries


# ---------------------------------------------------------------------------
# Store new memory
# ---------------------------------------------------------------------------

@router.post("/", response_model=MemoryResponse, status_code=status.HTTP_201_CREATED, summary="Store memory entry")
async def store_memory(payload: MemoryCreate, db: DBSession) -> MemoryResponse:
    """Create and store a new memory entry."""
    entry = MemoryEntry(
        memory_type=payload.memory_type,
        content=payload.content,
        relevance_score=payload.relevance_score,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


# ---------------------------------------------------------------------------
# Delete memory entry
# ---------------------------------------------------------------------------

@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete memory entry")
async def forget_memory(memory_id: str, db: DBSession) -> None:
    """Permanently delete (forget) a memory entry."""
    stmt = select(MemoryEntry).where(MemoryEntry.id == memory_id)
    result = await db.execute(stmt)
    entry = result.scalar_one_or_none()

    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Memory entry {memory_id} not found",
        )

    await db.delete(entry)
    await db.commit()


# ---------------------------------------------------------------------------
# Clear all memory entries (admin only)
# ---------------------------------------------------------------------------

@router.delete("/", status_code=status.HTTP_204_NO_CONTENT, summary="Clear all memory")
async def clear_all_memory(
    db: DBSession,
    _admin: Annotated[User, Depends(require_admin)],
) -> None:
    """Permanently delete all memory entries. Admin only."""
    from sqlalchemy import delete as sql_delete
    await db.execute(sql_delete(MemoryEntry))
    await db.commit()


# ---------------------------------------------------------------------------
# Memory statistics
# ---------------------------------------------------------------------------

@router.get("/stats", response_model=MemoryStats, summary="Get memory statistics")
async def get_memory_stats(db: DBSession) -> MemoryStats:
    """
    Return statistics about memory storage.

    Includes total entries, breakdown by type, average relevance, etc.
    """
    # Total entries
    count_stmt = select(func.count(MemoryEntry.id))
    count_result = await db.execute(count_stmt)
    total_entries = count_result.scalar() or 0

    if total_entries == 0:
        return MemoryStats(
            total_entries=0,
            by_type={},
            avg_relevance=0.0,
            oldest_entry=None,
            storage_efficiency=0.0,
        )

    # Count by type
    by_type_stmt = select(
        MemoryEntry.memory_type,
        func.count(MemoryEntry.id).label("count"),
    ).group_by(MemoryEntry.memory_type)
    by_type_result = await db.execute(by_type_stmt)
    by_type_rows = by_type_result.all()
    by_type = {row[0]: row[1] for row in by_type_rows}

    # Average relevance
    avg_rel_stmt = select(func.avg(MemoryEntry.relevance_score))
    avg_rel_result = await db.execute(avg_rel_stmt)
    avg_relevance = float(avg_rel_result.scalar() or 0.0)

    # Oldest entry
    oldest_stmt = select(func.min(MemoryEntry.created_at))
    oldest_result = await db.execute(oldest_stmt)
    oldest_entry = oldest_result.scalar()

    # Storage efficiency (entries with high relevance / total)
    high_rel_stmt = select(func.count(MemoryEntry.id)).where(
        MemoryEntry.relevance_score >= 0.7
    )
    high_rel_result = await db.execute(high_rel_stmt)
    high_rel_count = high_rel_result.scalar() or 0
    storage_efficiency = high_rel_count / total_entries if total_entries > 0 else 0.0

    return MemoryStats(
        total_entries=total_entries,
        by_type=by_type,
        avg_relevance=avg_relevance,
        oldest_entry=oldest_entry,
        storage_efficiency=min(storage_efficiency, 1.0),
    )


# ---------------------------------------------------------------------------
# Search memory
# ---------------------------------------------------------------------------

@router.post("/search", response_model=list[MemoryResponse], summary="Search memory")
async def search_memory(payload: MemorySearchRequest, db: DBSession) -> list[MemoryResponse]:
    """
    Search memory entries by query string.

    Performs basic content matching and optional type filtering.
    Returns top-k most relevant results sorted by relevance_score descending.
    """
    stmt = select(MemoryEntry)

    # Filter by type if provided
    if payload.memory_type:
        stmt = stmt.where(MemoryEntry.memory_type == payload.memory_type)

    # Content-based search (case-insensitive) — escape wildcards in user input
    safe_query = payload.query.replace("%", r"\%").replace("_", r"\_")
    stmt = stmt.where(MemoryEntry.content.ilike(f"%{safe_query}%"))

    # Sort by relevance score descending
    stmt = stmt.order_by(MemoryEntry.relevance_score.desc()).limit(payload.top_k)

    result = await db.execute(stmt)
    entries = result.scalars().all()

    if not entries:
        return []

    return entries
