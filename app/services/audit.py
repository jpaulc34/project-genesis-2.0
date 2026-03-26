"""Audit service: list audit entries."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.crud import audit as audit_crud
from app.schemas.audit import AuditEntryOut
from app.schemas.common import PaginatedResponse


class AuditService:
    """Orchestrates audit log read operations."""

    @staticmethod
    async def list_entries(
        db: AsyncSession,
        *,
        user_id: int | None = None,
        resource: str | None = None,
        action: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[AuditEntryOut]:
        page_size = min(page_size, 100)
        skip = (page - 1) * page_size
        entries, total = await audit_crud.list_entries(
            db,
            user_id=user_id,
            resource=resource,
            action=action,
            skip=skip,
            limit=page_size,
        )
        total_pages = (total + page_size - 1) // page_size if page_size else 0
        return PaginatedResponse[AuditEntryOut](
            results=[AuditEntryOut.model_validate(e) for e in entries],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
