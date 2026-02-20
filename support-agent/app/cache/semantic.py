"""Redis-backed semantic cache using cosine similarity on query embeddings."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import numpy as np
import redis.asyncio as aioredis

from app.config import settings

logger = logging.getLogger(__name__)

_CACHE_KEY_PREFIX = "semcache:"
_INDEX_KEY = "semcache:index"

_pool: aioredis.Redis | None = None


def _get_redis() -> aioredis.Redis:
    global _pool
    if _pool is None:
        _pool = aioredis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            decode_responses=True,
        )
    return _pool


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    va = np.array(a, dtype=np.float32)
    vb = np.array(b, dtype=np.float32)
    dot = np.dot(va, vb)
    norm = np.linalg.norm(va) * np.linalg.norm(vb)
    if norm == 0:
        return 0.0
    return float(dot / norm)


async def get_cached_response(
    query_embedding: list[float],
) -> dict[str, Any] | None:
    """Check cache for a semantically similar query. Returns cached response or None."""
    r = _get_redis()
    try:
        entry_ids = await r.zrevrange(_INDEX_KEY, 0, settings.cache_max_entries - 1)
    except Exception:
        logger.warning("Redis unavailable for cache read, skipping")
        return None

    for entry_id in entry_ids:
        raw = await r.get(f"{_CACHE_KEY_PREFIX}{entry_id}")
        if raw is None:
            # Expired entry still in the index — clean up
            await r.zrem(_INDEX_KEY, entry_id)
            continue

        entry = json.loads(raw)
        similarity = _cosine_similarity(query_embedding, entry["embedding"])

        if similarity >= settings.cache_similarity_threshold:
            logger.info(
                "Semantic cache HIT (similarity=%.4f, entry=%s)", similarity, entry_id
            )
            return entry["response"]

    return None


async def set_cached_response(
    query_embedding: list[float],
    response: dict[str, Any],
) -> None:
    """Store a response in the semantic cache."""
    r = _get_redis()
    entry_id = str(int(time.time() * 1000))
    payload = json.dumps({"embedding": query_embedding, "response": response})

    try:
        pipe = r.pipeline()
        pipe.set(f"{_CACHE_KEY_PREFIX}{entry_id}", payload, ex=settings.cache_ttl)
        pipe.zadd(_INDEX_KEY, {entry_id: time.time()})
        await pipe.execute()

        # Trim index to max entries
        count = await r.zcard(_INDEX_KEY)
        if count > settings.cache_max_entries:
            await r.zremrangebyrank(_INDEX_KEY, 0, count - settings.cache_max_entries - 1)

    except Exception:
        logger.warning("Redis unavailable for cache write, skipping")
