"""Session memory: sliding window + periodic summary stored in Postgres (async)."""

from __future__ import annotations

import logging
from typing import Any

from openai import AsyncOpenAI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.agent.prompts import SUMMARY_PROMPT
from app.config import settings
from app.rag.schema import Base, SessionMemory

logger = logging.getLogger(__name__)

_engine = None


def _get_engine():
    global _engine
    if _engine is None:
        _engine = create_async_engine(settings.database_url, pool_size=5)
    return _engine


async def ensure_tables() -> None:
    """Create tables if they don't exist."""
    engine = _get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session_memory(session_id: str) -> tuple[str, int]:
    """Return (summary, turn_count) for a session. Creates row if missing."""
    engine = _get_engine()
    async with AsyncSession(engine) as db:
        result = await db.execute(
            select(SessionMemory).filter_by(session_id=session_id)
        )
        mem = result.scalar_one_or_none()
        if mem is None:
            mem = SessionMemory(session_id=session_id, summary="", turn_count=0)
            db.add(mem)
            await db.commit()
            return "", 0
        return mem.summary, mem.turn_count


async def update_session_memory(
    session_id: str,
    messages: list[dict[str, Any]],
    turn_count: int,
) -> str:
    """Increment turn count. If threshold reached, regenerate summary."""
    engine = _get_engine()

    should_refresh = turn_count > 0 and turn_count % settings.summary_refresh_interval == 0
    summary = ""

    if should_refresh and messages:
        summary = await _generate_summary(messages)

    async with AsyncSession(engine) as db:
        result = await db.execute(
            select(SessionMemory).filter_by(session_id=session_id)
        )
        mem = result.scalar_one_or_none()
        if mem is None:
            mem = SessionMemory(session_id=session_id, summary="", turn_count=0)
            db.add(mem)

        mem.turn_count = turn_count
        if should_refresh:
            mem.summary = summary
        else:
            summary = mem.summary

        await db.commit()

    return summary


def sliding_window(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep only the last N messages (sliding window)."""
    return messages[-settings.sliding_window_size :]


async def _generate_summary(messages: list[dict[str, Any]]) -> str:
    """Call LLM to summarise the conversation so far."""
    conversation = "\n".join(
        f"{m.get('role', 'unknown')}: {m.get('content', '')}" for m in messages
    )
    prompt = SUMMARY_PROMPT.format(conversation=conversation[:3000])

    try:
        client = AsyncOpenAI(api_key=settings.openai_api_key)
        resp = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            max_completion_tokens=200,
            temperature=0.3,
        )
        return resp.choices[0].message.content.strip()
    except Exception:
        logger.exception("Failed to generate summary")
        return ""
