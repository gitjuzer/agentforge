"""
Tests for the Task API endpoints (/api/tasks/*).

Covers:
  - Create task (POST /)
  - Read single task (GET /{id})
  - Update task (PATCH /{id})
  - Delete task (DELETE /{id})
  - List tasks with status / sprint_id / assignee filters and pagination
  - Status transitions via the /move endpoint (valid and invalid)
  - Sprint assignment via /assign-sprint
  - Bulk update via /bulk-update
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from httpx import AsyncClient

from app.models.database import TaskStatus

pytestmark = pytest.mark.asyncio

BASE = "/api/tasks"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_payload(**overrides) -> dict:
    """Minimal valid task creation payload with optional overrides."""
    return {
        "title": "Test task",
        "description": "A descriptive test task for the suite",
        "priority": 3,
        "story_points": 3,
        **overrides,
    }


# ===========================================================================
# CREATE
# ===========================================================================

class TestCreateTask:
    async def test_returns_201(self, async_client: AsyncClient):
        resp = await async_client.post(BASE + "/", json=make_payload())
        assert resp.status_code == 201

    async def test_returns_task_with_uuid_id(self, async_client: AsyncClient):
        resp = await async_client.post(BASE + "/", json=make_payload(title="UUID task"))
        body = resp.json()
        assert "id" in body
        # Must be a parseable UUID string.
        from uuid import UUID
        UUID(body["id"])  # raises if not valid UUID
        assert body["title"] == "UUID task"

    async def test_default_status_is_backlog(self, async_client: AsyncClient):
        resp = await async_client.post(BASE + "/", json={"title": "Minimal task"})
        assert resp.status_code == 201
        assert resp.json()["status"] == "backlog"

    async def test_stores_assignee(self, async_client: AsyncClient):
        resp = await async_client.post(
            BASE + "/", json=make_payload(assignee="alice@example.com")
        )
        assert resp.json()["assignee"] == "alice@example.com"

    async def test_auto_estimates_story_points_when_omitted(self, async_client: AsyncClient):
        resp = await async_client.post(BASE + "/", json={"title": "No points task"})
        assert resp.status_code == 201
        assert resp.json()["story_points"] is not None

    async def test_stores_explicit_story_points(self, async_client: AsyncClient):
        resp = await async_client.post(BASE + "/", json=make_payload(story_points=8))
        assert resp.json()["story_points"] == 8

    async def test_missing_title_returns_422(self, async_client: AsyncClient):
        resp = await async_client.post(BASE + "/", json={"description": "no title here"})
        assert resp.status_code == 422


# ===========================================================================
# READ
# ===========================================================================

class TestGetTask:
    async def test_get_existing_task(self, async_client: AsyncClient, task_factory):
        task = await task_factory(title="Readable task")
        resp = await async_client.get(f"{BASE}/{task.id}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["id"] == str(task.id)
        assert body["title"] == "Readable task"

    async def test_get_nonexistent_returns_404(self, async_client: AsyncClient):
        resp = await async_client.get(f"{BASE}/{uuid4()}")
        assert resp.status_code == 404

    async def test_response_contains_all_core_fields(
        self, async_client: AsyncClient, task_factory
    ):
        task = await task_factory(story_points=5, assignee="bob")
        body = (await async_client.get(f"{BASE}/{task.id}")).json()
        for field in (
            "id", "title", "description", "status", "priority",
            "story_points", "assignee", "created_at", "updated_at",
        ):
            assert field in body, f"Missing field: {field}"
        assert body["story_points"] == 5
        assert body["assignee"] == "bob"


# ===========================================================================
# UPDATE
# ===========================================================================

class TestUpdateTask:
    async def test_patch_title(self, async_client: AsyncClient, task_factory):
        task = await task_factory()
        resp = await async_client.patch(
            f"{BASE}/{task.id}", json={"title": "Updated title"}
        )
        assert resp.status_code == 200
        assert resp.json()["title"] == "Updated title"

    async def test_patch_story_points(self, async_client: AsyncClient, task_factory):
        task = await task_factory(story_points=2)
        resp = await async_client.patch(f"{BASE}/{task.id}", json={"story_points": 13})
        assert resp.json()["story_points"] == 13

    async def test_patch_assignee(self, async_client: AsyncClient, task_factory):
        task = await task_factory()
        resp = await async_client.patch(f"{BASE}/{task.id}", json={"assignee": "carol"})
        assert resp.json()["assignee"] == "carol"

    async def test_patch_nonexistent_returns_404(self, async_client: AsyncClient):
        resp = await async_client.patch(f"{BASE}/{uuid4()}", json={"title": "ghost"})
        assert resp.status_code == 404

    async def test_patch_only_modifies_provided_fields(
        self, async_client: AsyncClient, task_factory
    ):
        task = await task_factory(title="Original", assignee="diana", story_points=5)
        await async_client.patch(f"{BASE}/{task.id}", json={"story_points": 8})
        body = (await async_client.get(f"{BASE}/{task.id}")).json()
        assert body["title"] == "Original"
        assert body["assignee"] == "diana"
        assert body["story_points"] == 8

    async def test_invalid_status_value_returns_422(
        self, async_client: AsyncClient, task_factory
    ):
        task = await task_factory()
        resp = await async_client.patch(f"{BASE}/{task.id}", json={"status": "flying"})
        assert resp.status_code == 422


# ===========================================================================
# DELETE
# ===========================================================================

class TestDeleteTask:
    async def test_delete_returns_204(self, async_client: AsyncClient, task_factory):
        task = await task_factory()
        resp = await async_client.delete(f"{BASE}/{task.id}")
        assert resp.status_code == 204

    async def test_deleted_task_is_not_found(self, async_client: AsyncClient, task_factory):
        task = await task_factory()
        await async_client.delete(f"{BASE}/{task.id}")
        resp = await async_client.get(f"{BASE}/{task.id}")
        assert resp.status_code == 404

    async def test_delete_nonexistent_returns_404(self, async_client: AsyncClient):
        resp = await async_client.delete(f"{BASE}/{uuid4()}")
        assert resp.status_code == 404


# ===========================================================================
# LIST with filters and pagination
# ===========================================================================

class TestListTasks:
    async def test_list_returns_200(self, async_client: AsyncClient):
        resp = await async_client.get(BASE + "/")
        assert resp.status_code == 200

    async def test_list_response_shape(self, async_client: AsyncClient):
        body = (await async_client.get(BASE + "/")).json()
        for key in ("items", "total", "page", "page_size"):
            assert key in body

    async def test_created_task_appears_in_list(
        self, async_client: AsyncClient, task_factory
    ):
        task = await task_factory(title="Listed task")
        body = (await async_client.get(BASE + "/")).json()
        ids = [t["id"] for t in body["items"]]
        assert str(task.id) in ids

    async def test_filter_by_status_in_progress(
        self, async_client: AsyncClient, task_factory
    ):
        await task_factory(status=TaskStatus.IN_PROGRESS)
        await task_factory(status=TaskStatus.BACKLOG)
        body = (
            await async_client.get(BASE + "/", params={"status": "in_progress"})
        ).json()
        assert all(t["status"] == "in_progress" for t in body["items"])

    async def test_filter_by_status_done(self, async_client: AsyncClient, task_factory):
        await task_factory(status=TaskStatus.DONE)
        body = (
            await async_client.get(BASE + "/", params={"status": "done"})
        ).json()
        assert all(t["status"] == "done" for t in body["items"])

    async def test_filter_by_sprint_id(
        self, async_client: AsyncClient, task_factory, sprint_factory
    ):
        sprint = await sprint_factory()
        await task_factory(sprint_id=sprint.id)
        await task_factory()  # control – no sprint

        body = (
            await async_client.get(BASE + "/", params={"sprint_id": str(sprint.id)})
        ).json()
        assert body["total"] >= 1
        assert all(t["sprint_id"] == str(sprint.id) for t in body["items"])

    async def test_filter_by_assignee(self, async_client: AsyncClient, task_factory):
        await task_factory(assignee="eve")
        await task_factory(assignee="frank")
        body = (
            await async_client.get(BASE + "/", params={"assignee": "eve"})
        ).json()
        assert all(t["assignee"] == "eve" for t in body["items"])

    async def test_pagination_pages_are_disjoint(
        self, async_client: AsyncClient, task_factory
    ):
        for i in range(6):
            await task_factory(title=f"Paginated {i}")

        page1 = (
            await async_client.get(BASE + "/", params={"page": 1, "page_size": 3})
        ).json()
        page2 = (
            await async_client.get(BASE + "/", params={"page": 2, "page_size": 3})
        ).json()

        ids1 = {t["id"] for t in page1["items"]}
        ids2 = {t["id"] for t in page2["items"]}
        assert ids1.isdisjoint(ids2), "Pagination pages must not overlap"


# ===========================================================================
# Status transitions
# ===========================================================================

class TestMoveTaskStatus:
    async def test_backlog_to_in_progress(
        self, async_client: AsyncClient, task_factory
    ):
        task = await task_factory(status=TaskStatus.BACKLOG)
        resp = await async_client.post(
            f"{BASE}/{task.id}/move", json={"new_status": "in_progress"}
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "in_progress"

    async def test_backlog_to_todo(self, async_client: AsyncClient, task_factory):
        task = await task_factory(status=TaskStatus.BACKLOG)
        resp = await async_client.post(
            f"{BASE}/{task.id}/move", json={"new_status": "todo"}
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "todo"

    async def test_in_progress_to_review(self, async_client: AsyncClient, task_factory):
        task = await task_factory(status=TaskStatus.IN_PROGRESS)
        resp = await async_client.post(
            f"{BASE}/{task.id}/move", json={"new_status": "review"}
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "review"

    async def test_review_to_done(self, async_client: AsyncClient, task_factory):
        task = await task_factory(status=TaskStatus.REVIEW)
        resp = await async_client.post(
            f"{BASE}/{task.id}/move", json={"new_status": "done"}
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "done"

    async def test_review_can_go_back_to_in_progress(
        self, async_client: AsyncClient, task_factory
    ):
        task = await task_factory(status=TaskStatus.REVIEW)
        resp = await async_client.post(
            f"{BASE}/{task.id}/move", json={"new_status": "in_progress"}
        )
        assert resp.status_code == 200

    async def test_invalid_backlog_to_done_returns_422(
        self, async_client: AsyncClient, task_factory
    ):
        task = await task_factory(status=TaskStatus.BACKLOG)
        resp = await async_client.post(
            f"{BASE}/{task.id}/move", json={"new_status": "done"}
        )
        assert resp.status_code == 422

    async def test_invalid_done_to_backlog_returns_422(
        self, async_client: AsyncClient, task_factory
    ):
        task = await task_factory(status=TaskStatus.DONE)
        resp = await async_client.post(
            f"{BASE}/{task.id}/move", json={"new_status": "backlog"}
        )
        assert resp.status_code == 422

    async def test_invalid_backlog_to_review_returns_422(
        self, async_client: AsyncClient, task_factory
    ):
        task = await task_factory(status=TaskStatus.BACKLOG)
        resp = await async_client.post(
            f"{BASE}/{task.id}/move", json={"new_status": "review"}
        )
        assert resp.status_code == 422

    async def test_nonexistent_task_returns_404(self, async_client: AsyncClient):
        resp = await async_client.post(
            f"{BASE}/{uuid4()}/move", json={"new_status": "in_progress"}
        )
        assert resp.status_code == 404


# ===========================================================================
# Sprint assignment
# ===========================================================================

class TestAssignToSprint:
    async def test_assign_task_to_sprint(
        self, async_client: AsyncClient, task_factory, sprint_factory
    ):
        task = await task_factory()
        sprint = await sprint_factory()
        resp = await async_client.post(
            f"{BASE}/{task.id}/assign-sprint", json={"sprint_id": str(sprint.id)}
        )
        assert resp.status_code == 200
        assert resp.json()["sprint_id"] == str(sprint.id)

    async def test_unassign_task_from_sprint(
        self, async_client: AsyncClient, task_factory, sprint_factory
    ):
        sprint = await sprint_factory()
        task = await task_factory(sprint_id=sprint.id)
        resp = await async_client.post(
            f"{BASE}/{task.id}/assign-sprint", json={"sprint_id": None}
        )
        assert resp.status_code == 200
        assert resp.json()["sprint_id"] is None

    async def test_assign_to_nonexistent_sprint_returns_404(
        self, async_client: AsyncClient, task_factory
    ):
        task = await task_factory()
        resp = await async_client.post(
            f"{BASE}/{task.id}/assign-sprint", json={"sprint_id": str(uuid4())}
        )
        assert resp.status_code == 404

    async def test_assign_nonexistent_task_returns_404(
        self, async_client: AsyncClient, sprint_factory
    ):
        sprint = await sprint_factory()
        resp = await async_client.post(
            f"{BASE}/{uuid4()}/assign-sprint", json={"sprint_id": str(sprint.id)}
        )
        assert resp.status_code == 404


# ===========================================================================
# Bulk update
# ===========================================================================

class TestBulkUpdate:
    async def test_bulk_update_assignee(self, async_client: AsyncClient, task_factory):
        t1 = await task_factory()
        t2 = await task_factory()
        resp = await async_client.post(
            f"{BASE}/bulk-update",
            json={
                "task_ids": [str(t1.id), str(t2.id)],
                "updates": {"assignee": "grace"},
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["updated_count"] == 2
        assert body["not_found_ids"] == []

    async def test_bulk_update_reports_missing_ids(
        self, async_client: AsyncClient, task_factory
    ):
        task = await task_factory()
        missing_id = str(uuid4())
        resp = await async_client.post(
            f"{BASE}/bulk-update",
            json={
                "task_ids": [str(task.id), missing_id],
                "updates": {"story_points": 2},
            },
        )
        body = resp.json()
        assert body["updated_count"] == 1
        assert missing_id in body["not_found_ids"]

    async def test_bulk_update_applies_to_all_found_tasks(
        self, async_client: AsyncClient, task_factory
    ):
        t1 = await task_factory(story_points=1)
        t2 = await task_factory(story_points=2)
        await async_client.post(
            f"{BASE}/bulk-update",
            json={
                "task_ids": [str(t1.id), str(t2.id)],
                "updates": {"story_points": 13},
            },
        )
        for task in (t1, t2):
            body = (await async_client.get(f"{BASE}/{task.id}")).json()
            assert body["story_points"] == 13

    async def test_empty_updates_dict_returns_zero_count(
        self, async_client: AsyncClient, task_factory
    ):
        task = await task_factory()
        resp = await async_client.post(
            f"{BASE}/bulk-update",
            json={"task_ids": [str(task.id)], "updates": {}},
        )
        assert resp.status_code == 200
        assert resp.json()["updated_count"] == 0
