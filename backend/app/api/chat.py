"""
Chat API router.

Provides:
  - POST /api/chat/        Single-turn chat (complete response)
  - POST /api/chat/stream  SSE streaming via chunked HTTP transfer
  - WS   /api/chat/ws     WebSocket streaming endpoint
"""

from __future__ import annotations

import json
import logging
from typing import Annotated, AsyncIterator, Optional

import anthropic
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db_session
from app.schemas.chat import ChatMessage, ChatRequest, ChatResponse, StreamChunk

logger = logging.getLogger(__name__)

router = APIRouter()

DBSession = Annotated[AsyncSession, Depends(get_db_session)]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Single-turn endpoint
# ---------------------------------------------------------------------------

@router.post("/", response_model=ChatResponse, summary="Single-turn chat")
async def chat(payload: ChatRequest, db: DBSession) -> ChatResponse:
    """
    Send a message (or full conversation history) and receive a complete LLM
    response.  The ``provider`` field routes the request to the correct backend.

    Only ``anthropic`` is fully implemented; other providers return HTTP 501.
    """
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


# ---------------------------------------------------------------------------
# SSE streaming endpoint
# ---------------------------------------------------------------------------

@router.post("/stream", summary="Streaming chat (SSE)")
async def chat_stream(payload: ChatRequest) -> StreamingResponse:
    """
    Stream a chat response as Server-Sent Events.

    Clients should read the response body as a stream and parse each
    ``data: {...}`` line as a ``StreamChunk``.  When ``done`` is ``true`` the
    stream is complete.
    """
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


# ---------------------------------------------------------------------------
# WebSocket streaming endpoint
# ---------------------------------------------------------------------------

@router.websocket("/ws")
async def chat_websocket(websocket: WebSocket) -> None:
    """
    WebSocket endpoint for interactive streaming chat.

    Protocol (JSON frames):
      Client  ->  Server: ``{"messages": [...], "provider": "anthropic", ...}``
      Server  ->  Client: ``{"delta": "...", "done": false}``  (repeated)
      Server  ->  Client: ``{"delta": "", "done": true}``      (stream end)
      Server  ->  Client: ``{"error": "...", "done": true}``   (on error)
    """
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
