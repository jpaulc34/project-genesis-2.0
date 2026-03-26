"""Redis-backed cache with graceful fallback when Redis is unavailable.

Sync operations block the event loop. Use the async_* functions from async routes
and middleware to avoid blocking (they run sync Redis in a thread pool).
"""

import asyncio
import json
from typing import Any

from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)

_redis_client: Any = None
_cache_enabled: bool = False


def _init_redis() -> bool:
    """Initialize Redis client. Returns True if cache is available."""
    global _redis_client, _cache_enabled
    if _redis_client is not None:
        return _cache_enabled
    url = (settings.REDIS_URL or "").strip()
    if not url:
        logger.info("Redis cache disabled (REDIS_URL empty)")
        _cache_enabled = False
        return False
    try:
        import redis
        _redis_client = redis.from_url(url, decode_responses=True)
        _redis_client.ping()
        _cache_enabled = True
        logger.info("Redis cache connected")
        return True
    except Exception as e:
        logger.warning("Redis cache unavailable, using no-op: %s", e)
        _redis_client = None
        _cache_enabled = False
        return False


def get(key: str) -> Any | None:
    """Get value from cache. Returns None if miss or cache disabled."""
    if not _init_redis():
        return None
    try:
        raw = _redis_client.get(key)
        if raw is None:
            return None
        return json.loads(raw)
    except Exception as e:
        logger.warning("Cache get error for key=%s: %s", key, e)
        return None


def set(key: str, value: Any, ttl: int | None = None) -> bool:
    """Set value in cache. Returns True on success."""
    if not _init_redis():
        return False
    ttl = ttl if ttl is not None else settings.CACHE_TTL_SECONDS
    try:
        _redis_client.setex(key, ttl, json.dumps(value, default=str))
        return True
    except Exception as e:
        logger.warning("Cache set error for key=%s: %s", key, e)
        return False


def delete(key: str) -> bool:
    """Delete key from cache. Returns True on success."""
    if not _init_redis():
        return False
    try:
        _redis_client.delete(key)
        return True
    except Exception as e:
        logger.warning("Cache delete error for key=%s: %s", key, e)
        return False


def incr(key: str, ttl_seconds: int) -> int:
    """Increment key by 1, set ttl on first use. Returns new value. Returns 0 if Redis unavailable."""
    if not _init_redis():
        return 0
    try:
        n = _redis_client.incr(key)
        if n == 1:
            _redis_client.expire(key, ttl_seconds)
        return n
    except Exception as e:
        logger.warning("Cache incr error for key=%s: %s", key, e)
        return 0


def delete_pattern(prefix: str) -> int:
    """Delete all keys matching prefix (e.g. 'product:' or 'product:123'). Returns count deleted."""
    if not _init_redis():
        return 0
    try:
        keys = list(_redis_client.scan_iter(match=f"{prefix}*", count=100))
        if keys:
            return _redis_client.delete(*keys)
        return 0
    except Exception as e:
        logger.warning("Cache delete_pattern error for prefix=%s: %s", prefix, e)
        return 0


def is_available() -> bool:
    """Return True if Redis cache is connected and usable."""
    return _init_redis()


def invalidate_products() -> None:
    """Invalidate all product-related cache (call on product/inventory mutations)."""
    delete_pattern("product:")
    delete_pattern("products:")


def invalidate_dashboard() -> None:
    """Invalidate dashboard and report caches (call on order/inventory mutations)."""
    delete("dashboard:summary")
    delete("dashboard:low_stock")
    delete_pattern("report:")

REPORT_CACHE_TTL = 300  # 5 min

# --- Async wrappers (use from async routes/middleware to avoid blocking event loop) ---


async def get_async(key: str) -> Any | None:
    """Async wrapper for get(). Use from async code."""
    return await asyncio.to_thread(get, key)


async def set_async(key: str, value: Any, ttl: int | None = None) -> bool:
    """Async wrapper for set(). Use from async code."""
    return await asyncio.to_thread(set, key, value, ttl)


async def delete_async(key: str) -> bool:
    """Async wrapper for delete(). Use from async code."""
    return await asyncio.to_thread(delete, key)


async def incr_async(key: str, ttl_seconds: int) -> int:
    """Async wrapper for incr(). Use from async code."""
    return await asyncio.to_thread(incr, key, ttl_seconds)


async def delete_pattern_async(prefix: str) -> int:
    """Async wrapper for delete_pattern(). Use from async code."""
    return await asyncio.to_thread(delete_pattern, prefix)


async def is_available_async() -> bool:
    """Async wrapper for is_available(). Use from async code."""
    return await asyncio.to_thread(is_available)


async def invalidate_products_async() -> None:
    """Async wrapper for invalidate_products(). Use from async code."""
    await delete_pattern_async("product:")
    await delete_pattern_async("products:")


async def invalidate_dashboard_async() -> None:
    """Async wrapper for invalidate_dashboard(). Use from async code."""
    await delete_async("dashboard:summary")
    await delete_async("dashboard:low_stock")
    await delete_pattern_async("report:")
