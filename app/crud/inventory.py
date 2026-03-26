from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.inventory import InventoryItem
from app.models.inventory_movement import InventoryMovement
from app.models.product import Variant, Product


async def list_inventory(
    db: AsyncSession,
    *,
    low_stock: bool | None = None,
    product_id: int | None = None,
    variant_id: int | None = None,
    q: str | None = None,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[InventoryItem], int]:
    """List inventory with optional filters and pagination. Returns (items, total_count)."""
    base = (
        select(InventoryItem)
        .options(joinedload(InventoryItem.variant).joinedload(Variant.product))
        .order_by(InventoryItem.id.desc())
    )
    count_base = select(func.count()).select_from(InventoryItem)

    if variant_id is not None:
        base = base.where(InventoryItem.variant_id == variant_id)
        count_base = count_base.where(InventoryItem.variant_id == variant_id)
    if product_id is not None:
        base = base.join(Variant).where(Variant.product_id == product_id)
        count_base = count_base.join(Variant).where(Variant.product_id == product_id)
    if low_stock is True:
        base = base.where(InventoryItem.stocks < InventoryItem.low_stock_threshold)
        count_base = count_base.where(InventoryItem.stocks < InventoryItem.low_stock_threshold)
    if q is not None and q.strip():
        pattern = f"%{q.strip()}%"
        if product_id is None:
            base = base.join(Variant).join(Product)
            count_base = count_base.join(Variant).join(Product)
        else:
            base = base.join(Product, Variant.product_id == Product.id)
            count_base = count_base.join(Product, Variant.product_id == Product.id)
        cond = or_(
            Product.name.ilike(pattern),
            Product.sku.ilike(pattern),
            Variant.name.ilike(pattern),
            Variant.sku.ilike(pattern),
        )
        base = base.where(cond)
        count_base = count_base.where(cond)

    total_result = await db.execute(count_base)
    total = total_result.scalar() or 0

    stmt = base.offset(skip).limit(limit)
    result = await db.execute(stmt)
    items = list(result.unique().scalars().all())
    return items, total


async def get_inventory_by_variant(db: AsyncSession, variant_id: int) -> InventoryItem | None:
    result = await db.execute(
        select(InventoryItem).where(InventoryItem.variant_id == variant_id)
    )
    return result.scalar_one_or_none()


async def get_or_create_inventory_for_variant(
    db: AsyncSession,
    variant_id: int,
    *,
    default_stocks: int = 0,
    default_threshold: int = 5,
) -> InventoryItem:
    item = await get_inventory_by_variant(db, variant_id)
    if item:
        return item
    item = InventoryItem(
        variant_id=variant_id,
        stocks=default_stocks,
        low_stock_threshold=default_threshold,
    )
    db.add(item)
    await db.flush()
    return item


async def get_available_stock(db: AsyncSession, variant_id: int) -> int:
    """Return current stock for variant (0 if no inventory row)."""
    item = await get_inventory_by_variant(db, variant_id)
    return item.stocks if item else 0


async def get_available_stock_batch(db: AsyncSession, variant_ids: list[int]) -> dict[int, int]:
    """Return {variant_id: stocks} for all given variant IDs. Missing variants get 0. Use to avoid N+1."""
    out: dict[int, int] = {vid: 0 for vid in variant_ids}
    if not variant_ids:
        return out
    result = await db.execute(
        select(InventoryItem.variant_id, InventoryItem.stocks).where(
            InventoryItem.variant_id.in_(variant_ids)
        )
    )
    for row in result.all():
        out[row[0]] = row[1]
    return out


async def record_movement(
    db: AsyncSession,
    variant_id: int,
    quantity_delta: int,
    movement_type: str,
    *,
    reference_type: str | None = None,
    reference_id: int | None = None,
    notes: str | None = None,
    created_by_id: int | None = None,
) -> InventoryMovement:
    """Insert an inventory movement row. Caller commits."""
    m = InventoryMovement(
        variant_id=variant_id,
        quantity_delta=quantity_delta,
        movement_type=movement_type,
        reference_type=reference_type,
        reference_id=reference_id,
        notes=notes,
        created_by_id=created_by_id,
    )
    db.add(m)
    await db.flush()
    return m


async def adjust_stocks(
    db: AsyncSession,
    variant_id: int,
    delta: int,
    *,
    commit: bool = True,
    movement_type: str | None = None,
    reference_type: str | None = None,
    reference_id: int | None = None,
    notes: str | None = None,
    created_by_id: int | None = None,
) -> InventoryItem:
    """Adjust stock by delta. If movement_type is set, record a movement. If commit=False, caller must commit."""
    item = await get_or_create_inventory_for_variant(db, variant_id)
    item.stocks += delta
    if movement_type is not None:
        await record_movement(
            db,
            variant_id,
            delta,
            movement_type,
            reference_type=reference_type,
            reference_id=reference_id,
            notes=notes,
            created_by_id=created_by_id,
        )
    if commit:
        await db.commit()
        await db.refresh(item)
    return item


async def patch_inventory(
    db: AsyncSession,
    variant_id: int,
    low_stock_threshold: int | None = None,
    description: str | None = None,
) -> InventoryItem | None:
    item = await get_inventory_by_variant(db, variant_id)
    if not item:
        return None
    if low_stock_threshold is not None:
        item.low_stock_threshold = low_stock_threshold
    if description is not None:
        item.description = description
    await db.commit()
    await db.refresh(item)
    return item


async def list_movements(
    db: AsyncSession,
    *,
    variant_id: int | None = None,
    movement_type: str | None = None,
    reference_type: str | None = None,
    reference_id: int | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[InventoryMovement], int]:
    """List inventory movements with optional filters. Returns (items, total_count)."""
    base = select(InventoryMovement).order_by(InventoryMovement.id.desc())
    count_base = select(func.count()).select_from(InventoryMovement)

    if variant_id is not None:
        base = base.where(InventoryMovement.variant_id == variant_id)
        count_base = count_base.where(InventoryMovement.variant_id == variant_id)
    if movement_type is not None:
        base = base.where(InventoryMovement.movement_type == movement_type)
        count_base = count_base.where(InventoryMovement.movement_type == movement_type)
    if reference_type is not None:
        base = base.where(InventoryMovement.reference_type == reference_type)
        count_base = count_base.where(InventoryMovement.reference_type == reference_type)
    if reference_id is not None:
        base = base.where(InventoryMovement.reference_id == reference_id)
        count_base = count_base.where(InventoryMovement.reference_id == reference_id)

    total_result = await db.execute(count_base)
    total = total_result.scalar() or 0
    stmt = base.offset(skip).limit(limit)
    result = await db.execute(stmt)
    items = list(result.scalars().all())
    return items, total
