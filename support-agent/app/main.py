"""FastAPI entry point for the Support Agent with SSE streaming."""

from __future__ import annotations

import json
import logging
import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from app.agent.graph import run_agent, run_agent_stream
from app.config import settings
from app.observability.metrics import RequestTimer, app_metrics
from app.observability.tracing import setup_tracing

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
    setup_tracing()
    logger.info("Support Agent starting up")
    yield
    # Shutdown
    logger.info("Support Agent shutting down")


app = FastAPI(
    title="Enterprise Support Agent",
    version="0.2.0",
    lifespan=lifespan,
)


# ---- Request / Response models ----

class ChatRequest(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    message: str = Field(..., min_length=1, max_length=4000)


class Citation(BaseModel):
    source: str
    chunk_id: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    actions: list[dict[str, Any]]
    session_id: str


# ---- SSE event generator ----

async def _stream_events(session_id: str, message: str):
    """Yield SSE events from the agent pipeline."""
    async for event in run_agent_stream(session_id, message):
        event_type = event["event"]
        data = event["data"]

        if isinstance(data, str):
            yield {"event": event_type, "data": data}
        else:
            yield {"event": event_type, "data": json.dumps(data)}


# ---- Endpoints ----

@app.post("/chat")
async def chat(req: ChatRequest):
    """Streaming chat endpoint using Server-Sent Events."""
    with RequestTimer():
        try:
            return EventSourceResponse(
                _stream_events(req.session_id, req.message),
                media_type="text/event-stream",
            )
        except Exception:
            logger.exception("Agent error")
            raise HTTPException(status_code=500, detail="Internal agent error")


@app.post("/chat/sync", response_model=ChatResponse)
async def chat_sync(req: ChatRequest) -> ChatResponse:
    """Non-streaming chat endpoint (backwards compatible)."""
    with RequestTimer():
        try:
            result = await run_agent(session_id=req.session_id, message=req.message)
            return ChatResponse(**result)
        except Exception:
            logger.exception("Agent error")
            raise HTTPException(status_code=500, detail="Internal agent error")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/metrics", response_class=PlainTextResponse)
async def metrics() -> str:
    """Prometheus-compatible metrics endpoint."""
    return app_metrics.prometheus_format()


@app.get("/metrics/json")
async def metrics_json() -> dict[str, Any]:
    """JSON metrics endpoint."""
    return app_metrics.snapshot()
