"""Centralized exception handling for the API.

All error responses include a machine-readable `code` (e.g. NOT_FOUND, VALIDATION_ERROR)
so clients can branch on code instead of status or message.
"""

import json

from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder

from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)

# Keys that must never appear in error responses (passwords, tokens, etc.)
_SENSITIVE_KEYS = frozenset(
    {"password", "refresh_token", "token", "secret", "api_key", "access_token"}
)

# Standard error codes per status (RFC-style; clients can rely on these)
STATUS_TO_CODE = {
    status.HTTP_400_BAD_REQUEST: "BAD_REQUEST",
    status.HTTP_401_UNAUTHORIZED: "UNAUTHORIZED",
    status.HTTP_403_FORBIDDEN: "FORBIDDEN",
    status.HTTP_404_NOT_FOUND: "NOT_FOUND",
    status.HTTP_409_CONFLICT: "CONFLICT",
    status.HTTP_422_UNPROCESSABLE_ENTITY: "VALIDATION_ERROR",
    status.HTTP_429_TOO_MANY_REQUESTS: "TOO_MANY_REQUESTS",
    status.HTTP_500_INTERNAL_SERVER_ERROR: "INTERNAL_SERVER_ERROR",
    status.HTTP_413_REQUEST_ENTITY_TOO_LARGE: "REQUEST_ENTITY_TOO_LARGE",
}


def _redact_sensitive(body: str | dict | None) -> str | None:
    """Redact sensitive fields from request body. Returns None in production."""
    if settings.is_production:
        return None
    if body is None:
        return None
    # FastAPI may pass exc.body as already-parsed dict for JSON requests (e.g. login)
    if isinstance(body, dict):
        data = body
    else:
        body_str = body if isinstance(body, str) else None
        if not body_str or not body_str.strip():
            return body_str
        try:
            data = json.loads(body_str)
        except (json.JSONDecodeError, TypeError):
            return "[REDACTED - invalid JSON]"
    if not isinstance(data, dict):
        return str(data) if data is not None else None
    redacted = {}
    for k, v in data.items():
        key_lower = k.lower()
        if any(s in key_lower for s in _SENSITIVE_KEYS):
            redacted[k] = "[REDACTED]"
        else:
            redacted[k] = v
    return json.dumps(redacted)


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "")


def _error_code(status_code: int) -> str:
    return STATUS_TO_CODE.get(status_code, "ERROR")


async def http_exception_handler(request: Request, exc) -> JSONResponse:
    """Handle HTTPException with consistent JSON: detail, code, optional request_id."""
    detail = exc.detail if isinstance(exc.detail, (str, dict)) else str(exc.detail)
    body: dict = {"detail": detail, "code": _error_code(exc.status_code)}
    if _request_id(request):
        body["request_id"] = _request_id(request)
    return JSONResponse(status_code=exc.status_code, content=body)


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    raw_body = exc.body
    if isinstance(raw_body, (bytes, bytearray)):
        raw_body = raw_body.decode("utf-8", errors="replace")
    body_safe = _redact_sensitive(raw_body) if raw_body else None

    payload: dict = {
        "detail": exc.errors(),
        "code": "VALIDATION_ERROR",
    }
    if body_safe is not None:
        payload["body"] = body_safe
    if _request_id(request):
        payload["request_id"] = _request_id(request)
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=jsonable_encoder(payload),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log and return 500; never leak stack trace to client in prod."""
    rid = _request_id(request)
    logger.exception("Unhandled exception request_id=%s path=%s", rid, request.url.path)
    body: dict = {"detail": "Internal server error", "code": "INTERNAL_SERVER_ERROR"}
    if rid:
        body["request_id"] = rid
    if not settings.is_production:
        body["debug"] = str(exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=body,
    )
