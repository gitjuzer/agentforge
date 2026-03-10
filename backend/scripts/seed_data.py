"""Standalone script to seed the database with sample data for development."""

import asyncio
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

# Set default DATABASE_URL if not already set
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./dev.db")

from app.models.database import (
    Base,
    ExecutionLog,
    MemoryEntry,
    MemoryType,
    ModelProfile,
    SkillScore,
    Sprint,
    SprintStatus,
    Task,
    TaskStatus,
)
from app.models.user import User, UserRole
from app.core.database import engine, AsyncSessionLocal
from app.core.security import hash_password


async def seed_database() -> None:
    """Populate the database with sample data."""
    print("Creating database tables...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("Tables created successfully.")

    now = datetime.now(timezone.utc)

    async with AsyncSessionLocal() as session:
        # --- Users ---
        print("\nInserting users...")
        admin_id = uuid4()
        dev_id = uuid4()
        viewer_id = uuid4()

        users = [
            User(id=admin_id, email="admin@agentforge.dev", password_hash=hash_password("admin123!"), display_name="Admin User", role=UserRole.ADMIN),
            User(id=dev_id, email="alice@agentforge.dev", password_hash=hash_password("alice123!"), display_name="Alice Developer", role=UserRole.DEVELOPER),
            User(id=viewer_id, email="viewer@agentforge.dev", password_hash=hash_password("viewer123!"), display_name="View Only", role=UserRole.VIEWER),
        ]
        session.add_all(users)
        print("  3 users inserted.")

        # --- Sprints ---
        print("\nInserting sprints...")
        sprint_1_id = uuid4()
        sprint_2_id = uuid4()

        sprint_1 = Sprint(
            id=sprint_1_id,
            name="Sprint 1 - Foundation",
            goal="Set up core infrastructure and basic CRUD",
            start_date=now - timedelta(days=21),
            end_date=now - timedelta(days=7),
            status=SprintStatus.COMPLETED,
        )
        sprint_2 = Sprint(
            id=sprint_2_id,
            name="Sprint 2 - Intelligence",
            goal="Implement adaptive routing and skill detection",
            start_date=now - timedelta(days=7),
            end_date=now + timedelta(days=7),
            status=SprintStatus.ACTIVE,
        )
        session.add_all([sprint_1, sprint_2])
        print("  2 sprints inserted.")

        # --- Tasks ---
        print("Inserting tasks...")
        task_ids = []
        tasks_data = [
            # Sprint 1 — completed: core infrastructure
            ("Set up FastAPI backend with async SQLAlchemy", TaskStatus.DONE, sprint_1_id, 5, 8, str(admin_id),
             "Configure FastAPI app factory, async database engine, CORS, lifespan events, and health endpoint."),
            ("Implement task and sprint CRUD APIs", TaskStatus.DONE, sprint_1_id, 4, 8, str(dev_id),
             "Full REST endpoints for tasks (create, read, update, delete, move, bulk-update) and sprints (CRUD, start, complete, metrics)."),
            ("Build React frontend with Kanban board", TaskStatus.DONE, sprint_1_id, 4, 8, str(dev_id),
             "Dashboard, TaskBoard with drag-drop, Sprints page, Chat, Metrics, Settings. Zustand stores, Vite proxy, TailwindCSS."),
            ("Add WebSocket real-time notifications", TaskStatus.DONE, sprint_1_id, 3, 5, str(dev_id),
             "ConnectionManager for broadcasting, useWebSocket hook with exponential backoff, live task/sprint updates."),
            ("Implement JWT authentication and RBAC", TaskStatus.DONE, sprint_1_id, 5, 8, str(admin_id),
             "JWT access/refresh tokens, bcrypt password hashing, role-based permissions (admin, developer, viewer), AuthGuard, login/register pages."),
            # Sprint 2 — active: adaptive intelligence layer
            ("Implement adaptive model router", TaskStatus.DONE, sprint_2_id, 5, 8, str(dev_id),
             "Complexity scorer, model selector based on task type, fallback escalation chain, cost optimizer."),
            ("Build skill detection and calibration system", TaskStatus.DONE, sprint_2_id, 4, 5, str(dev_id),
             "Skill taxonomy (9 categories), benchmarking framework, live calibrator, degradation detection."),
            ("Implement memory management system", TaskStatus.IN_PROGRESS, sprint_2_id, 4, 8, str(dev_id),
             "Short-term (LRU), long-term (ChromaDB), episodic, and semantic memory tiers with consolidation."),
            ("Add LLM-powered code generation and debugging", TaskStatus.IN_PROGRESS, sprint_2_id, 3, 5, str(admin_id),
             "AsyncAnthropic code gen, pytest subprocess runner, LLM-powered error analysis with context."),
            ("Build human-in-the-loop approval gates", TaskStatus.TODO, sprint_2_id, 4, 5, str(dev_id),
             "Approval gates for high-cost operations, override mechanism, feedback collection, pair programming mode."),
            ("Add semantic search for memory and tasks", TaskStatus.TODO, sprint_2_id, 3, 3, str(dev_id),
             "ChromaDB vector search integration, relevance scoring, cross-tier memory queries."),
        ]

        for title, status, sprint_id, priority, story_points, assignee, description in tasks_data:
            task_id = uuid4()
            task_ids.append(task_id)
            task = Task(
                id=task_id,
                title=title,
                description=description,
                status=status,
                sprint_id=sprint_id,
                priority=priority,
                story_points=story_points,
                assignee=assignee,
            )
            session.add(task)
        print(f"  {len(tasks_data)} tasks inserted.")

        # --- Model Profiles ---
        print("Inserting model profiles...")
        model_profiles = [
            ModelProfile(
                id=uuid4(),
                model_name="opus",
                task_type="complex_reasoning",
                success_rate=0.95,
                avg_latency_ms=4500.0,
                avg_cost=0.037,
                total_tasks=150,
            ),
            ModelProfile(
                id=uuid4(),
                model_name="sonnet",
                task_type="general_coding",
                success_rate=0.88,
                avg_latency_ms=2200.0,
                avg_cost=0.010,
                total_tasks=320,
            ),
            ModelProfile(
                id=uuid4(),
                model_name="haiku",
                task_type="boilerplate",
                success_rate=0.72,
                avg_latency_ms=800.0,
                avg_cost=0.0003,
                total_tasks=580,
            ),
        ]
        session.add_all(model_profiles)
        print("  3 model profiles inserted.")

        # --- Skill Scores ---
        print("Inserting skill scores...")
        skill_data = [
            ("opus", "code_generation", 95.0, 0.92),
            ("opus", "debugging", 92.0, 0.88),
            ("opus", "testing", 90.0, 0.85),
            ("sonnet", "code_generation", 85.0, 0.80),
            ("sonnet", "debugging", 82.0, 0.78),
            ("sonnet", "testing", 88.0, 0.82),
            ("haiku", "code_generation", 70.0, 0.65),
            ("haiku", "debugging", 60.0, 0.60),
            ("haiku", "testing", 65.0, 0.62),
        ]
        for model_name, skill_name, score, confidence in skill_data:
            session.add(
                SkillScore(
                    id=uuid4(),
                    model_name=model_name,
                    skill_name=skill_name,
                    score=score,
                    confidence=confidence,
                    measured_at=now,
                )
            )
        print("  9 skill scores inserted.")

        # --- Memory Entries ---
        print("Inserting memory entries...")
        memory_data = [
            (MemoryType.SHORT_TERM, "User prefers async/await patterns", 0.8),
            (MemoryType.LONG_TERM, "Project architecture: FastAPI + React + PostgreSQL", 0.95),
            (MemoryType.EPISODIC, "Successfully completed API endpoint implementation", 0.7),
            (MemoryType.SEMANTIC, "Code pattern: always use uuid4() for primary keys", 0.85),
            (MemoryType.LONG_TERM, "Best practice: use timezone-aware datetimes everywhere", 0.9),
        ]
        for mem_type, content, relevance in memory_data:
            session.add(
                MemoryEntry(
                    id=uuid4(),
                    memory_type=mem_type,
                    content=content,
                    relevance_score=relevance,
                )
            )
        print("  5 memory entries inserted.")

        # --- Execution Logs ---
        print("Inserting execution logs...")
        for i, task_id in enumerate(task_ids[:3]):
            session.add(
                ExecutionLog(
                    id=uuid4(),
                    task_id=task_id,
                    model_used=["opus", "sonnet", "haiku"][i],
                    prompt_tokens=500 + (i * 200),
                    completion_tokens=800 + (i * 150),
                    cost=0.0045 + (i * 0.003),
                    latency_ms=2500.0 + (i * 1000),
                    success=True,
                )
            )
        print("  3 execution logs inserted.")

        await session.commit()
        print("\nDatabase seeding completed successfully!")


if __name__ == "__main__":
    asyncio.run(seed_database())
