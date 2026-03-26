"""Audit log API: list entries for admins (who did what, when)."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_role
from app.schemas.audit import AuditEntryOut
from app.schemas.common import PaginatedResponse
from app.services import AuditService

router = APIRouter(prefix="/audit")


@router.get("", response_model=PaginatedResponse[AuditEntryOut])
async def list_audit(
    user_id: int | None = None,
    resource: str | None = None,
    action: str | None = None,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_role("Admin")),
):
    """List audit entries. Only callable by Admin users. Pagination via page and page_size (max 100)."""
    return await AuditService.list_entries(
        db,
        user_id=user_id,
        resource=resource,
        action=action,
        page=page,
        page_size=page_size,
    )
