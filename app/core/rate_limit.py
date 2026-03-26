from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import settings


def _key_func(request):
    """Rate limit by client IP. Only use X-Forwarded-For when TRUST_PROXY=True (behind trusted proxy)."""
    if settings.TRUST_PROXY:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return get_remote_address(request)


limiter = Limiter(key_func=_key_func)
