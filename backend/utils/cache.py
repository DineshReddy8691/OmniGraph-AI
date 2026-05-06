import json
from typing import Any, Optional
import redis.asyncio as aioredis
from backend.config import settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_redis_client: Optional[aioredis.Redis] = None


async def get_redis() -> aioredis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(
            settings.redis_url, encoding="utf-8", decode_responses=True
        )
    return _redis_client


async def cache_get(key: str) -> Optional[Any]:
    try:
        client = await get_redis()
        raw = await client.get(key)
        if raw is None:
            return None
        return json.loads(raw)
    except Exception as exc:
        logger.warning("Cache get failed for key=%s: %s", key, exc)
        return None


async def cache_set(key: str, value: Any, ttl: int = 3600) -> None:
    try:
        client = await get_redis()
        await client.setex(key, ttl, json.dumps(value, default=str))
    except Exception as exc:
        logger.warning("Cache set failed for key=%s: %s", key, exc)


async def cache_delete(key: str) -> None:
    try:
        client = await get_redis()
        await client.delete(key)
    except Exception as exc:
        logger.warning("Cache delete failed for key=%s: %s", key, exc)


async def cache_delete_pattern(pattern: str) -> None:
    try:
        client = await get_redis()
        keys = await client.keys(pattern)
        if keys:
            await client.delete(*keys)
    except Exception as exc:
        logger.warning("Cache delete pattern failed for %s: %s", pattern, exc)
