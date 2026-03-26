"""Idempotency for critical mutations. Client sends Idempotency-Key header; duplicate requests return cached response."""

from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.cache import get_async, set_async, is_available_async
from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)

IDEMPOTENCY_PREFIX = "idempotency:"
MAX_KEY_LENGTH = 128


def get_idempotency_key(request: Request) -> str | None:
    """Extract and validate Idempotency-Key header. Returns None if missing or invalid."""
    key = request.headers.get("Idempotency-Key")
    if not key or not key.strip():
        return None
    key = key.strip()
    if len(key) > MAX_KEY_LENGTH:
        return None
    return key


async def get_cached_response(key: str) -> dict | None:
    """Return cached response dict with status_code and content, or None."""
    if not await is_available_async():
        return None
    stored = await get_async(f"{IDEMPOTENCY_PREFIX}{key}")
    if not stored or not isinstance(stored, dict):
        return None
    return stored


async def set_cached_response(key: str, status_code: int, content: dict) -> bool:
    """Store response for this idempotency key. TTL from settings."""
    if not await is_available_async():
        return False
    cache_key = f"{IDEMPOTENCY_PREFIX}{key}"
    return await set_async(
        cache_key,
        {"status_code": status_code, "content": content},
        ttl=settings.IDEMPOTENCY_TTL_SECONDS,
    )


def idempotent_json_response(cached: dict):
    """Build JSONResponse from cached idempotency entry."""
    return JSONResponse(
        status_code=cached.get("status_code", 200),
        content=cached.get("content", {}),
    )
