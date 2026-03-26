from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.schemas.category import CategoryCreate, CategoryOut, CategoryUpdate
from app.schemas.common import PaginatedResponse
from app.services import CategoryService

router = APIRouter(prefix="/categories", dependencies=[Depends(require_permission("products", write=False))])


@router.get("", response_model=PaginatedResponse[CategoryOut])
async def list_categories(
    page: int = 1,
    page_size: int = 20,
    q: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """List categories (sorted by sort_order, name). Optional search (name, slug). Pagination via page and page_size (max 100)."""
    return await CategoryService.list_categories(db, page=page, page_size=page_size, q=q)


@router.get("/{category_id}", response_model=CategoryOut)
async def get_category(category_id: int, db: AsyncSession = Depends(get_db)):
    c = await CategoryService.get_category(db, category_id)
    if not c:
        raise HTTPException(404, "Not found")
    return c


@router.post("", response_model=CategoryOut)
async def create_category(
    payload: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_permission("products", write=True)),
):
    try:
        return await CategoryService.create_category(db, payload)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.put("/{category_id}", response_model=CategoryOut)
async def update_category(
    category_id: int,
    payload: CategoryUpdate,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_permission("products", write=True)),
):
    try:
        c = await CategoryService.update_category(db, category_id, payload)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not c:
        raise HTTPException(404, "Not found")
    return c


@router.delete("/{category_id}")
async def delete_category(
    category_id: int,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_permission("products", write=True)),
):
    ok = await CategoryService.delete_category(db, category_id)
    if not ok:
        raise HTTPException(404, "Not found")
    return {"ok": True}
