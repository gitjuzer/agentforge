"""Authentication API router: register, login, me, refresh."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
)
from app.models.user import User
from app.schemas.auth import TokenResponse, UserCreate, UserLogin, UserResponse
from app.services.auth_service import AuthService


class RefreshRequest(BaseModel):
    token: str

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]


def _build_tokens(user: User) -> TokenResponse:
    user_id = str(user.id)
    return TokenResponse(
        access_token=create_access_token(user_id, user.role.value),
        refresh_token=create_refresh_token(user_id),
        user=UserResponse.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(payload: UserCreate, db: DBSession) -> TokenResponse:
    service = AuthService(db)
    user = await service.create_user(payload)
    return _build_tokens(user)


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: DBSession) -> TokenResponse:
    service = AuthService(db)
    user = await service.authenticate(payload.email, payload.password)
    return _build_tokens(user)


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, db: DBSession) -> TokenResponse:
    payload_data = decode_token(payload.token)
    if payload_data.get("type") != "refresh":
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
    service = AuthService(db)
    user = await service.get_user_by_id(UUID(payload_data["sub"]))
    if user is None:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return _build_tokens(user)
