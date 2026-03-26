"""Category service: list, get, create, update, delete categories."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.crud import category as category_crud
from app.models.category import Category
from app.schemas.common import PaginatedResponse
from app.schemas.category import CategoryCreate, CategoryOut, CategoryUpdate


class CategoryService:
    """Orchestrates category operations."""

    @staticmethod
    async def list_categories(
        db: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        q: str | None = None,
    ) -> PaginatedResponse[CategoryOut]:
        page_size = min(page_size, 100)
        skip = (page - 1) * page_size
        items, total = await category_crud.list_categories(
            db, skip=skip, limit=page_size, q=q
        )
        total_pages = (total + page_size - 1) // page_size if page_size else 0
        return PaginatedResponse[CategoryOut](
            results=[CategoryOut.model_validate(c) for c in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    async def get_category(db: AsyncSession, category_id: int) -> CategoryOut | None:
        c = await category_crud.get_category(db, category_id)
        return CategoryOut.model_validate(c) if c else None

    @staticmethod
    async def create_category(db: AsyncSession, payload: CategoryCreate) -> CategoryOut:
        existing = await category_crud.get_category_by_slug(db, payload.slug)
        if existing:
            raise ValueError(f"Category with slug '{payload.slug}' already exists")
        created = await category_crud.create_category(db, payload)
        return CategoryOut.model_validate(created)

    @staticmethod
    async def update_category(
        db: AsyncSession,
        category_id: int,
        payload: CategoryUpdate,
    ) -> CategoryOut | None:
        c = await category_crud.get_category(db, category_id)
        if not c:
            return None
        if payload.slug is not None:
            existing = await category_crud.get_category_by_slug(db, payload.slug)
            if existing and existing.id != category_id:
                raise ValueError(f"Category with slug '{payload.slug}' already exists")
        updated = await category_crud.update_category(db, c, payload)
        return CategoryOut.model_validate(updated)

    @staticmethod
    async def delete_category(db: AsyncSession, category_id: int) -> bool:
        c = await category_crud.get_category(db, category_id)
        if not c:
            return False
        await category_crud.delete_category(db, c)
        return True
