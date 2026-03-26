from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category


async def list_categories(
    db: AsyncSession, skip: int = 0, limit: int = 20, q: str | None = None
) -> tuple[list[Category], int]:
    base = select(Category)
    if q:
        like = f"%{q}%"
        base = base.where(
            (Category.name.ilike(like)) | (Category.slug.ilike(like))
        )
    count_result = await db.execute(select(func.count()).select_from(base.subquery()))
    total = count_result.scalar() or 0
    result = await db.execute(
        base.order_by(Category.sort_order, Category.name).offset(skip).limit(limit)
    )
    return list(result.scalars().all()), total


async def get_category(db: AsyncSession, category_id: int) -> Category | None:
    result = await db.execute(select(Category).where(Category.id == category_id))
    return result.scalar_one_or_none()


async def get_category_by_slug(db: AsyncSession, slug: str) -> Category | None:
    result = await db.execute(select(Category).where(Category.slug == slug))
    return result.scalar_one_or_none()


async def create_category(db: AsyncSession, payload) -> Category:
    c = Category(
        name=payload.name,
        slug=payload.slug,
        description=getattr(payload, "description", None),
        parent_id=getattr(payload, "parent_id", None),
        sort_order=getattr(payload, "sort_order", 0),
    )
    db.add(c)
    await db.commit()
    await db.refresh(c)
    return c


async def update_category(db: AsyncSession, category: Category, payload) -> Category:
    if payload.name is not None:
        category.name = payload.name
    if payload.slug is not None:
        category.slug = payload.slug
    if hasattr(payload, "description"):
        category.description = payload.description
    if hasattr(payload, "parent_id"):
        category.parent_id = payload.parent_id
    if payload.sort_order is not None:
        category.sort_order = payload.sort_order
    await db.commit()
    await db.refresh(category)
    return category


async def delete_category(db: AsyncSession, category: Category) -> None:
    await db.delete(category)
    await db.commit()
