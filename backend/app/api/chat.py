"""
Chat API router.

Provides:
  - GET  /api/chat/messages       List all persistent chat messages
  - POST /api/chat/messages       Add a chat message (user or agent)
  - POST /api/chat/               Single-turn chat (Anthropic API, complete response)
  - POST /api/chat/stream         SSE streaming via chunked HTTP transfer
  - WS   /api/chat/ws             WebSocket streaming endpoint
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Annotated, AsyncIterator, Optional
from uuid import UUID

import anthropic
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db_session
from app.core.security import get_current_user
from app.core.ws_manager import manager
from app.models.chat import ChatMessage as ChatMessageDB
from app.models.user import User
from app.schemas.chat import ChatMessage, ChatRequest, ChatResponse, StreamChunk

logger = logging.getLogger(__name__)

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]


# ─── Persistent message schemas ──────────────────────────────────────────────

class ChatMessageCreate(BaseModel):
    role: str = Field(..., pattern="^(user|agent|system)$")
    content: str
    model: Optional[str] = None
    author_id: Optional[str] = None
    author_nickname: Optional[str] = None


def _serialize_msg(msg: ChatMessageDB) -> dict:
    return {
        "id": str(msg.id),
        "role": msg.role,
        "content": msg.content,
        "model": msg.model,
        "author_id": str(msg.author_id) if msg.author_id else None,
        "author_nickname": msg.author_nickname,
        "timestamp": msg.created_at.isoformat() if msg.created_at else "",
        "tokens": {"input": msg.tokens_input or 0, "output": msg.tokens_output or 0},
    }


# ─── Persistent message endpoints ────────────────────────────────────────────

@router.get("/messages")
async def list_messages(db: DBSession, current_user: CurrentUser) -> dict:
    """Return all chat messages ordered by creation time."""
    stmt = select(ChatMessageDB).order_by(ChatMessageDB.created_at.asc())
    result = await db.execute(stmt)
    messages = result.scalars().all()
    return {"items": [_serialize_msg(m) for m in messages]}


@router.post("/messages", status_code=status.HTTP_201_CREATED)
async def add_message(payload: ChatMessageCreate, db: DBSession, current_user: CurrentUser) -> dict:
    """Add a chat message and broadcast it via WebSocket."""
    msg = ChatMessageDB(
        role=payload.role,
        content=payload.content,
        model=payload.model,
        author_id=UUID(payload.author_id) if payload.author_id else None,
        author_nickname=payload.author_nickname,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)

    serialized = _serialize_msg(msg)

    # Broadcast to all connected WebSocket clients
    await manager.broadcast(json.dumps({
        "type": "chat_message",
        "payload": serialized,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }))

    return serialized


# ─── Helpers for Anthropic API ────────────────────────────────────────────────

def _build_client() -> anthropic.AsyncAnthropic:
    return anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)


def _resolve_model(provider: str, model_id: Optional[str]) -> str:
    if model_id:
        return model_id
    defaults = {
        "anthropic": "claude-opus-4-6",
        "openai": "gpt-4o",
        "local": "llama-3",
    }
    return defaults.get(provider, "claude-opus-4-6")


def _to_anthropic_messages(messages: list[ChatMessage]) -> list[dict]:
    return [{"role": m.role, "content": m.content} for m in messages]


async def _stream_anthropic(
    messages: list[ChatMessage],
    model: str,
    system_prompt: Optional[str],
    max_tokens: int,
) -> AsyncIterator[str]:
    """Yield SSE-formatted data frames from an Anthropic streaming call."""
    client = _build_client()
    kwargs: dict = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": _to_anthropic_messages(messages),
    }
    if system_prompt:
        kwargs["system"] = system_prompt

    async with client.messages.stream(**kwargs) as stream:
        async for text in stream.text_stream:
            chunk = StreamChunk(delta=text, done=False)
            yield f"data: {chunk.model_dump_json()}\n\n"

    yield f"data: {StreamChunk(delta='', done=True).model_dump_json()}\n\n"


# ─── Single-turn endpoint ────────────────────────────────────────────────────

@router.post("/", response_model=ChatResponse, summary="Single-turn chat")
async def chat(payload: ChatRequest, db: DBSession) -> ChatResponse:
    model = _resolve_model(payload.provider, payload.model_id)

    if payload.provider == "anthropic":
        client = _build_client()
        kwargs: dict = {
            "model": model,
            "max_tokens": payload.max_tokens,
            "messages": _to_anthropic_messages(payload.messages),
        }
        if payload.system_prompt:
            kwargs["system"] = payload.system_prompt

        try:
            response = await client.messages.create(**kwargs)
        except anthropic.APIError as exc:
            logger.exception("Anthropic API error")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Upstream LLM error: {exc}",
            )

        return ChatResponse(
            content=response.content[0].text,
            model=model,
            provider=payload.provider,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail=f"Provider '{payload.provider}' is not yet supported.",
    )


# ─── SSE streaming endpoint ──────────────────────────────────────────────────

@router.post("/stream", summary="Streaming chat (SSE)")
async def chat_stream(payload: ChatRequest) -> StreamingResponse:
    if payload.provider != "anthropic":
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=f"Streaming for provider '{payload.provider}' is not yet supported.",
        )

    model = _resolve_model(payload.provider, payload.model_id)

    return StreamingResponse(
        _stream_anthropic(
            messages=payload.messages,
            model=model,
            system_prompt=payload.system_prompt,
            max_tokens=payload.max_tokens,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ─── WebSocket streaming endpoint ────────────────────────────────────────────

@router.websocket("/ws")
async def chat_websocket(websocket: WebSocket) -> None:
    await websocket.accept()
    logger.info("Chat WebSocket connection opened")

    try:
        while True:
            raw = await websocket.receive_text()

            try:
                data = json.loads(raw)
                payload = ChatRequest(**data)
            except Exception as exc:
                await websocket.send_text(
                    json.dumps({"error": f"Invalid request: {exc}", "done": True})
                )
                continue

            if payload.provider != "anthropic":
                await websocket.send_text(
                    json.dumps({"error": "Provider not supported via WebSocket", "done": True})
                )
                continue

            model = _resolve_model(payload.provider, payload.model_id)
            client = _build_client()
            kwargs: dict = {
                "model": model,
                "max_tokens": payload.max_tokens,
                "messages": _to_anthropic_messages(payload.messages),
            }
            if payload.system_prompt:
                kwargs["system"] = payload.system_prompt

            try:
                async with client.messages.stream(**kwargs) as stream:
                    async for text in stream.text_stream:
                        frame = StreamChunk(delta=text, done=False)
                        await websocket.send_text(frame.model_dump_json())

                await websocket.send_text(
                    StreamChunk(delta="", done=True).model_dump_json()
                )
            except anthropic.APIError as exc:
                logger.exception("Anthropic API error in WebSocket handler")
                await websocket.send_text(
                    json.dumps({"error": str(exc), "done": True})
                )

    except WebSocketDisconnect:
        logger.info("Chat WebSocket connection closed")
