"""Pydantic schemas for the Chat API."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    """A single message in a conversation."""
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str


class ChatRequest(BaseModel):
    """Request body for chat endpoints."""
    messages: list[ChatMessage]
    provider: str = Field(default="anthropic", pattern="^(anthropic|openai|local)$")
    model_id: Optional[str] = None
    system_prompt: Optional[str] = None
    max_tokens: int = Field(default=2048, ge=1, le=8192)


class ChatResponse(BaseModel):
    """Response from single-turn chat endpoint."""
    content: str
    model: str
    provider: str
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None


class StreamChunk(BaseModel):
    """A single chunk in a streaming response."""
    delta: str
    done: bool
