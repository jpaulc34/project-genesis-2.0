"""CRUD for audit log."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog


async def create(
    db: AsyncSession,
    *,
    user_id: int | None,
    user_email: str,
    action: str,
    resource: str,
    resource_id: int | None = None,
    details: str | None = None,
    request_id: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        user_email=user_email,
        action=action,
        resource=resource,
        resource_id=resource_id,
        details=details,
        request_id=request_id,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


def _audit_base_query(
    user_id: int | None = None,
    resource: str | None = None,
    action: str | None = None,
):
    stmt = select(AuditLog)
    if user_id is not None:
        stmt = stmt.where(AuditLog.user_id == user_id)
    if resource:
        stmt = stmt.where(AuditLog.resource == resource)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    return stmt


async def list_entries(
    db: AsyncSession,
    *,
    user_id: int | None = None,
    resource: str | None = None,
    action: str | None = None,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[AuditLog], int]:
    base = _audit_base_query(user_id=user_id, resource=resource, action=action)
    count_result = await db.execute(
        select(func.count()).select_from(base.subquery())
    )
    total = count_result.scalar() or 0
    stmt = base.order_by(AuditLog.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all()), total
