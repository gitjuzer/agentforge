"""
Pytest fixtures for the AgentForge backend test suite.

Provides:
  - async_client   - httpx AsyncClient backed by an in-memory SQLite database
  - db_session     - async SQLAlchemy session rolled back after each test
  - task_factory   - coroutine factory that creates and persists Task rows
  - sprint_factory - coroutine factory that creates and persists Sprint rows
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Callable
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.database import get_db_session
from app.models.database import Base, Sprint, SprintStatus, Task, TaskStatus
from app.main import app

# ---------------------------------------------------------------------------
# Isolated in-memory SQLite engine (per test session)
# ---------------------------------------------------------------------------

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False,
)

TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


# ---------------------------------------------------------------------------
# Session-scoped event loop (required for shared async fixtures)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def event_loop():
    """Single event loop shared across all tests in the session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# Create all tables once per session; drop on teardown
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture(scope="session", autouse=True)
async def create_tables():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


# ---------------------------------------------------------------------------
# Per-test transactional session
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture()
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Yield an ``AsyncSession`` whose transaction is rolled back at the end of
    each test, providing full isolation without table truncation.
    """
    async with TestSessionLocal() as session:
        async with session.begin():
            yield session
            await session.rollback()


# ---------------------------------------------------------------------------
# Override the FastAPI ``get_db_session`` dependency
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture()
async def async_client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """
    ``AsyncClient`` for making HTTP requests against the FastAPI app in tests.

    ``get_db_session`` is overridden so every endpoint and service call within
    a test shares the same rolled-back session.
    """

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db_session] = _override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Task factory
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture()
def task_factory(db_session: AsyncSession) -> Callable[..., Any]:
    """
    Return an async callable that creates and flushes a ``Task`` row.

    Usage::

        task = await task_factory(title="My task", status=TaskStatus.IN_PROGRESS)
        task = await task_factory(title="Alt syntax", status="in_progress")
    """

    async def _create(
        title: str = "Sample task",
        description: str = "A sample task for testing",
        status: TaskStatus | str = TaskStatus.BACKLOG,
        priority: int = 3,
        story_points: int = 3,
        assignee: Optional[str] = None,
        sprint_id: Optional[UUID] = None,
        parent_id: Optional[UUID] = None,
    ) -> Task:
        if isinstance(status, str):
            status = TaskStatus(status)
        task = Task(
            id=uuid4(),
            title=title,
            description=description,
            status=status,
            priority=priority,
            story_points=story_points,
            assignee=assignee,
            sprint_id=sprint_id,
            parent_id=parent_id,
        )
        db_session.add(task)
        await db_session.flush()
        return task

    return _create


# ---------------------------------------------------------------------------
# Sprint factory
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture()
def sprint_factory(db_session: AsyncSession) -> Callable[..., Any]:
    """
    Return an async callable that creates and flushes a ``Sprint`` row.

    Usage::

        sprint = await sprint_factory(name="Sprint 1", status=SprintStatus.ACTIVE)
    """

    async def _create(
        name: str = "Test Sprint",
        goal: str = "Ship the MVP",
        start_date: datetime = datetime(2026, 3, 1, tzinfo=timezone.utc),
        end_date: datetime = datetime(2026, 3, 14, tzinfo=timezone.utc),
        status: SprintStatus | str = SprintStatus.PLANNING,
    ) -> Sprint:
        if isinstance(status, str):
            status = SprintStatus(status)
        sprint = Sprint(
            id=uuid4(),
            name=name,
            goal=goal,
            start_date=start_date,
            end_date=end_date,
            status=status,
        )
        db_session.add(sprint)
        await db_session.flush()
        return sprint

    return _create
