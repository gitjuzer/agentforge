"""Role-based access control dependencies and permission checks.

Provides reusable FastAPI dependencies for guarding endpoints by user
role, plus a helper for fine-grained task-level authorization.
"""

from typing import Callable

from fastapi import Depends, HTTPException, status

from app.core.security import get_current_user
from app.models.user import User, UserRole


# ---------------------------------------------------------------------------
# Role-gating dependency factory
# ---------------------------------------------------------------------------

def require_role(*roles: UserRole) -> Callable[..., User]:
    """Return a FastAPI dependency that enforces role membership.

    Usage::

        @router.post("/admin-only")
        async def admin_endpoint(user: User = Depends(require_role(UserRole.ADMIN))):
            ...
    """
    allowed = set(roles)

    async def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            allowed_names = ", ".join(sorted(r.value for r in allowed))
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Role '{current_user.role.value}' is not permitted. "
                    f"Required: {allowed_names}"
                ),
            )
        return current_user

    return _dependency


# ---------------------------------------------------------------------------
# Pre-built convenience dependencies
# ---------------------------------------------------------------------------

require_admin = require_role(UserRole.ADMIN)
require_developer_or_admin = require_role(UserRole.ADMIN, UserRole.DEVELOPER)
require_authenticated = get_current_user


# ---------------------------------------------------------------------------
# Task-level permission check
# ---------------------------------------------------------------------------

def check_task_permission(
    current_user: User,
    task_assignee: str | None,
    action: str,
) -> None:
    """Verify *current_user* may perform *action* on a task.

    Rules:
        * **Admin** — always allowed.
        * **Viewer** — never allowed for write actions.
        * **Developer** — allowed only when the task is assigned to them
          (matched by user id *or* email).

    Raises:
        HTTPException(403): When the user lacks permission.
    """
    if current_user.role == UserRole.ADMIN:
        return

    if current_user.role == UserRole.VIEWER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Viewers are not allowed to {action}",
        )

    # Developer — can edit unassigned tasks or tasks assigned to them
    user_id_str = str(current_user.id)
    # Allow if task is unassigned
    if task_assignee is None:
        return
    # Allow if assigned to this user (by id or email)
    if task_assignee in (user_id_str, current_user.email):
        return
    # Allow if assignee is a model name (not a user-specific assignment)
    if task_assignee in ("auto", "opus", "sonnet", "haiku"):
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=(
            f"Developers can only {action} tasks assigned to them"
        ),
    )
