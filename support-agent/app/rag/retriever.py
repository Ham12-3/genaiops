"""Retrieve top-k chunks from pgvector by cosine similarity (async)."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from openai import AsyncOpenAI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config import settings

logger = logging.getLogger(__name__)

_async_engine = None


def _get_async_engine():
    global _async_engine
    if _async_engine is None:
        _async_engine = create_async_engine(settings.database_url, pool_size=5)
    return _async_engine


@dataclass
class RetrievedChunk:
    filename: str
    chunk_index: int
    text: str
    score: float


async def embed_query(query: str) -> list[float]:
    """Embed a query string using OpenAI (async)."""
    client = AsyncOpenAI(api_key=settings.openai_api_key)
    resp = await client.embeddings.create(model=settings.embedding_model, input=[query])
    return resp.data[0].embedding


async def retrieve(query: str, top_k: int | None = None, query_embedding: list[float] | None = None) -> list[RetrievedChunk]:
    """Return the top_k most similar chunks for the query."""
    top_k = top_k or settings.top_k

    if query_embedding is None:
        query_embedding = await embed_query(query)

    engine = _get_async_engine()
    sql = text(
        """
        SELECT filename, chunk_index, text,
               1 - (embedding <=> CAST(:emb AS vector)) AS score
        FROM document_chunks
        ORDER BY embedding <=> CAST(:emb AS vector)
        LIMIT :k
        """
    )
    async with AsyncSession(engine) as session:
        result = await session.execute(sql, {"emb": str(query_embedding), "k": top_k})
        rows = result.fetchall()

    results = [
        RetrievedChunk(
            filename=r.filename,
            chunk_index=r.chunk_index,
            text=r.text,
            score=float(r.score),
        )
        for r in rows
    ]
    logger.info(
        "Retrieved %d chunks for query (top score=%.3f)",
        len(results),
        results[0].score if results else 0,
    )
    return results
