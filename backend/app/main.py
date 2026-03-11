"""
AgentForge FastAPI application entry point.

Configures CORS, lifespan events, a global WebSocket endpoint, and all API
routers.
"""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import close_db, init_db
from app.core.ws_manager import ConnectionManager, manager
from app.api import tasks, sprints, chat, auth, users, brainstorm, agents
from app.api import settings as settings_api
from app.api import models as models_router
from app.api import memory, skills
from app.api.metrics import router as metrics_router
from app.api.observations import router as observations_router

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application startup and shutdown logic."""
    logger.info("AgentForge backend starting up...")
    await init_db()
    logger.info("Database initialised.")
    yield
    logger.info("AgentForge backend shutting down...")
    await close_db()


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.API_TITLE,
        description="Adaptive multi-model LLM agent for SWE project management",
        version=settings.API_VERSION,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # ------------------------------------------------------------------
    # CORS
    # ------------------------------------------------------------------
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=settings.CORS_CREDENTIALS,
        allow_methods=settings.CORS_METHODS,
        allow_headers=settings.CORS_HEADERS,
    )

    # ------------------------------------------------------------------
    # Routers
    # ------------------------------------------------------------------
    app.include_router(tasks.router, prefix="/api/tasks", tags=["tasks"])
    app.include_router(sprints.router, prefix="/api/sprints", tags=["sprints"])
    app.include_router(models_router.router, prefix="/api/models", tags=["models"])
    app.include_router(memory.router, prefix="/api/memory", tags=["memory"])
    app.include_router(skills.router, prefix="/api/skills", tags=["skills"])
    app.include_router(chat.router, prefix="/api/chat", tags=["chat"])
    app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
    app.include_router(users.router, prefix="/api/users", tags=["users"])
    app.include_router(brainstorm.router, prefix="/api/brainstorm", tags=["brainstorm"])
    app.include_router(agents.router, prefix="/api/agents", tags=["agents"])
    app.include_router(metrics_router, prefix="/api/metrics", tags=["metrics"])
    app.include_router(observations_router, prefix="/api/observations", tags=["observations"])
    app.include_router(settings_api.router, prefix="/api/settings", tags=["settings"])

    # ------------------------------------------------------------------
    # Global WebSocket endpoint (system-level notifications / streaming)
    # ------------------------------------------------------------------
    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        """
        Global WebSocket for server-sent events such as task updates,
        sprint state changes, and LLM streaming messages.

        Protocol:
          - Client sends any text frame as a heartbeat or command.
          - Server echoes ``ack:<message>`` to confirm receipt.
          - Broadcasts from server code reach all connected clients via
            ``manager.broadcast()``.
        """
        await manager.connect(websocket)
        try:
            while True:
                data = await websocket.receive_text()
                try:
                    parsed = json.loads(data)
                    if parsed.get("type") == "ping":
                        await websocket.send_text(json.dumps({"type": "pong"}))
                    else:
                        await websocket.send_text(json.dumps({"type": "ack", "data": parsed}))
                except (json.JSONDecodeError, TypeError):
                    await websocket.send_text(json.dumps({"type": "ack", "data": data}))
        except WebSocketDisconnect:
            manager.disconnect(websocket)

    # ------------------------------------------------------------------
    # Health check
    # ------------------------------------------------------------------
    @app.get("/health", tags=["health"])
    async def health_check() -> dict[str, str]:
        return {"status": "ok", "version": settings.API_VERSION}

    return app


app = create_app()
