from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.schemas.common import PaginatedResponse
from app.schemas.inventory import InventoryListOut, InventoryMovementOut
from app.services import InventoryService

router = APIRouter(prefix="/inventory")


@router.get(
    "",
    response_model=PaginatedResponse[InventoryListOut],
    dependencies=[Depends(require_permission("inventory", write=False))],
)
async def list_inventory(
    low_stock: bool | None = None,
    product_id: int | None = None,
    variant_id: int | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """List inventory with variant and product info. All filters optional. Supports pagination via page and page_size (max 100)."""
    page_size = min(page_size, 100)
    skip = (page - 1) * page_size
    items, total = await InventoryService.list_inventory(
        db,
        low_stock=low_stock,
        product_id=product_id,
        variant_id=variant_id,
        q=q,
        skip=skip,
        limit=page_size,
    )
    total_pages = (total + page_size - 1) // page_size if page_size else 0
    return PaginatedResponse(
        results=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get(
    "/movements",
    response_model=PaginatedResponse[InventoryMovementOut],
    dependencies=[Depends(require_permission("inventory", write=False))],
)
async def list_movements(
    variant_id: int | None = None,
    movement_type: str | None = None,
    reference_type: str | None = None,
    reference_id: int | None = None,
    page: int = 1,
    page_size: int = 50,
    db: AsyncSession = Depends(get_db),
):
    """List inventory movements (sale, return, refund, adjustment). Filter by variant, type, reference. Max page_size 100."""
    page_size = min(page_size, 100)
    skip = (page - 1) * page_size
    items, total = await InventoryService.list_movements(
        db,
        variant_id=variant_id,
        movement_type=movement_type,
        reference_type=reference_type,
        reference_id=reference_id,
        skip=skip,
        limit=page_size,
    )
    total_pages = (total + page_size - 1) // page_size if page_size else 0
    return PaginatedResponse(
        results=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )
