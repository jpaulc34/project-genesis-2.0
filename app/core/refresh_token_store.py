"""Refresh token storage (Redis). One-time use: consume invalidates the token for rotation."""

from app.core.cache import get_async, set_async, delete_async, is_available_async
from app.core.logging_config import get_logger

logger = get_logger(__name__)

REFRESH_PREFIX = "refresh:"


async def store_refresh_token(jti: str, subject: str, ttl_seconds: int) -> bool:
    """Store refresh token jti -> subject so we can validate and consume it later."""
    if not await is_available_async():
        return False
    key = f"{REFRESH_PREFIX}{jti}"
    return await set_async(key, subject, ttl=ttl_seconds)


async def consume_refresh_token(jti: str, expected_sub: str) -> bool:
    """Validate and consume refresh token (one-time use). Returns True if valid and deleted."""
    if not await is_available_async():
        return False
    key = f"{REFRESH_PREFIX}{jti}"
    stored = await get_async(key)
    if stored is None:
        return False
    if stored != expected_sub:
        return False
    await delete_async(key)
    return True
