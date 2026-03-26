"""Token revocation (logout). Uses Redis to blocklist JWT jti until token expiry."""

from app.core.cache import get_async, set_async, is_available_async
from app.core.logging_config import get_logger

logger = get_logger(__name__)

REVOKED_PREFIX = "revoked:token:"


async def revoke_token(jti: str, ttl_seconds: int) -> bool:
    """Mark token as revoked. Call on logout. TTL should match remaining token lifetime."""
    if not await is_available_async():
        return False
    key = f"{REVOKED_PREFIX}{jti}"
    ok = await set_async(key, "1", ttl=ttl_seconds)
    if not ok:
        logger.warning("Token revoke failed for jti=%s", jti[:8])
    return ok


async def is_token_revoked(jti: str) -> bool:
    """Return True if token was revoked (e.g. after logout)."""
    if not await is_available_async():
        return False
    key = f"{REVOKED_PREFIX}{jti}"
    return (await get_async(key)) is not None
