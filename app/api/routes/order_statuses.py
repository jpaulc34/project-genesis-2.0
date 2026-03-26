from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.schemas.common import PaginatedResponse
from app.schemas.order import OrderStatusOut
from app.crud import order as crud

router = APIRouter(
    prefix="/order-statuses",
    dependencies=[Depends(require_permission("order", write=False))],
)


@router.get("", response_model=PaginatedResponse[OrderStatusOut])
async def list_order_statuses(
    db: AsyncSession = Depends(get_db),
    page: int = 1,
    page_size: int = 20,
):
    """List order statuses. Pagination via page and page_size (max 100)."""
    page_size = min(page_size, 100)
    skip = (page - 1) * page_size
    items, total = await crud.list_order_statuses(db, skip=skip, limit=page_size)
    total_pages = (total + page_size - 1) // page_size if page_size else 0
    return {
        "results": [OrderStatusOut.model_validate(s) for s in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }
