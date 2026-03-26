"""Security and observability middleware."""

import re
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse

from app.core.config import settings
from app.core.logging_config import get_logger
from app.core.cache import incr_async as cache_incr_async, is_available_async as cache_available_async

logger = get_logger(__name__)


def _client_ip(request: Request) -> str:
    """Same as rate_limit key_func. Only use X-Forwarded-For when TRUST_PROXY=True."""
    if settings.TRUST_PROXY:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host or "unknown"
    return "unknown"


def _parse_rate_limit_config(value: str) -> tuple[int, int]:
    """Parse e.g. '100/minute' -> (100, 60). Default (100, 60)."""
    m = re.match(r"^(\d+)/(minute|second|hour)$", (value or "").strip().lower())
    if not m:
        return 100, 60
    limit = int(m.group(1))
    unit = m.group(2)
    window = 60 if unit == "minute" else 1 if unit == "second" else 3600
    return limit, window


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Reject request body larger than MAX_BODY_SIZE_BYTES (413)."""

    async def dispatch(self, request: Request, call_next) -> Response:
        cl = request.headers.get("Content-Length")
        if cl:
            try:
                size = int(cl)
                if size > settings.MAX_BODY_SIZE_BYTES:
                    return JSONResponse(
                        status_code=413,
                        content={
                            "detail": "Request body too large",
                            "code": "REQUEST_ENTITY_TOO_LARGE",
                            "request_id": getattr(request.state, "request_id", ""),
                        },
                    )
            except ValueError:
                pass
        return await call_next(request)


class ApiRateLimitMiddleware(BaseHTTPMiddleware):
    """Global rate limit for /api/v1/* (fixed window per client IP)."""

    async def dispatch(self, request: Request, call_next) -> Response:
        if not request.url.path.startswith("/api/v1"):
            return await call_next(request)

        limit, window_seconds = _parse_rate_limit_config(settings.RATE_LIMIT_API)
        if not await cache_available_async():
            return await call_next(request)

        client_id = _client_ip(request)
        window_id = int(time.time() // window_seconds)
        key = f"ratelimit:api:{client_id}:{window_id}"
        count = await cache_incr_async(key, window_seconds)
        if count > limit:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Too many requests",
                    "code": "TOO_MANY_REQUESTS",
                    "request_id": getattr(request.state, "request_id", ""),
                },
            )
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security-related response headers."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Add X-Request-ID to requests and responses for tracing."""

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
