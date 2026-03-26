from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ApiError(BaseModel):
    """Standard error response. All 4xx/5xx responses include `detail` and `code`."""

    detail: str | list[dict] = Field(..., description="Human-readable message or list of validation errors")
    code: str = Field(
        ...,
        description="Machine-readable code: BAD_REQUEST, UNAUTHORIZED, FORBIDDEN, NOT_FOUND, "
        "VALIDATION_ERROR, TOO_MANY_REQUESTS, REQUEST_ENTITY_TOO_LARGE, INTERNAL_SERVER_ERROR",
    )
    request_id: str | None = Field(None, description="Request ID for support/tracing")


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated list response."""

    results: list[T]
    total: int = Field(..., description="Total number of items")
    page: int = Field(..., ge=1, description="Current page (1-based)")
    page_size: int = Field(..., ge=1, le=100, description="Items per page")
    total_pages: int = Field(..., ge=0, description="Total number of pages")
