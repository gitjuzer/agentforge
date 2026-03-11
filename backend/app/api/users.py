"""User management API router (admin-only)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.permissions import require_admin
from app.models.user import User
from app.schemas.auth import UserResponse, UserUpdate

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]
AdminUser = Annotated[User, Depends(require_admin)]


@router.get("/", response_model=list[UserResponse])
async def list_users(admin: AdminUser, db: DBSession) -> list[UserResponse]:
    from app.services.auth_service import AuthService
    service = AuthService(db)
    users, _ = await service.list_users()
    return [UserResponse.model_validate(u) for u in users]


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: UUID, payload: UserUpdate, admin: AdminUser, db: DBSession,
) -> UserResponse:
    from app.services.auth_service import AuthService
    service = AuthService(db)
    updates = payload.model_dump(exclude_unset=True)
    user = await service.update_user(user_id, **updates)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return UserResponse.model_validate(user)


@router.delete("/{user_id}", status_code=204)
async def delete_user(user_id: UUID, admin: AdminUser, db: DBSession) -> None:
    if user_id == admin.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot delete your own account")
    from app.services.auth_service import AuthService
    service = AuthService(db)
    if not await service.delete_user(user_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
