"""Pydantic schemas for Agent Persona."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.personas import PersonaRole


class AgentPersonaBase(BaseModel):
    name: str = Field(..., max_length=100)
    role: PersonaRole = PersonaRole.GENERAL
    system_prompt: str
    allowed_tools: Optional[str] = None
    is_active: bool = True


class AgentPersonaCreate(AgentPersonaBase):
    pass


class AgentPersonaUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    role: Optional[PersonaRole] = None
    system_prompt: Optional[str] = None
    allowed_tools: Optional[str] = None
    is_active: Optional[bool] = None


class AgentPersonaResponse(AgentPersonaBase):
    id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
