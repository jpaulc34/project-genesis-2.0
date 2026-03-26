"""Audit trail: record who did what and emit admin-visible logs."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.core.logging_config import get_logger
from app.crud import audit as audit_crud

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.models.user import User

logger = get_logger(__name__)


async def record(
    db: AsyncSession,
    user: User,
    action: str,
    resource: str,
    resource_id: int | None = None,
    details: str | None = None,
    request_id: str | None = None,
) -> None:
    """Persist an audit entry and log it so admins can see e.g. 'user X updated Y'."""
    await audit_crud.create(
        db,
        user_id=user.id,
        user_email=user.email,
        action=action,
        resource=resource,
        resource_id=resource_id,
        details=details,
        request_id=request_id,
    )
    msg = _format_message(user.email, action, resource, resource_id, details)
    logger.info("AUDIT | %s", msg)


def _format_message(
    user_email: str,
    action: str,
    resource: str,
    resource_id: int | None,
    details: str | None,
) -> str:
    parts = [f"user={user_email}", action, resource]
    if resource_id is not None:
        parts.append(str(resource_id))
    if details:
        parts.append(details)
    return " ".join(parts)
