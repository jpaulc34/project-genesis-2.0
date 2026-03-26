from types import SimpleNamespace

from sqlalchemy import delete, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.product import Product, ProductImage, Variant, product_categories
from app.models.inventory import InventoryItem
from app.models.category import Category


def _payload_to_update_dict(payload) -> dict:
    """Support both Pydantic (model_dump) and SimpleNamespace for update payloads."""
    if hasattr(payload, "model_dump"):
        return payload.model_dump(exclude_unset=True, exclude={"category_ids"})
    return {k: getattr(payload, k) for k in ("sku", "name", "description", "image", "cost", "is_active") if hasattr(payload, k) and getattr(payload, k) is not None}


async def _recalc_product_price_range(db: AsyncSession, product_id: int) -> None:
    """Set product.price_min and price_max from variant prices. Call after variant changes."""
    from sqlalchemy import update
    result = await db.execute(
        select(func.min(Variant.price), func.max(Variant.price)).where(Variant.product_id == product_id)
    )
    row = result.one_or_none()
    if row and row[0] is not None and row[1] is not None:
        await db.execute(update(Product).where(Product.id == product_id).values(price_min=row[0], price_max=row[1]))

INVENTORY_EXCLUDE = {"stocks", "low_stock_threshold", "description"}
DEFAULT_VARIANT_SUFFIX = "-01"


async def list_products(
    db: AsyncSession,
    q: str | None = None,
    status: str | None = None,
    category_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    in_stock: bool | None = None,
    *,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[Product], int]:
    """List products with optional search, status, category, price range, in-stock filter and pagination. Returns (items, total_count)."""
    base = (
        select(Product)
        .options(
            selectinload(Product.variants).selectinload(Variant.inventory),
            selectinload(Product.images),
            selectinload(Product.categories),
        )
    )
    count_stmt = select(func.count()).select_from(Product)
    if q:
        like = f"%{q}%"
        cond = (
            (Product.name.ilike(like))
            | (Product.sku.ilike(like))
            | (Product.product_code.ilike(like))
            | ((Product.description.isnot(None)) & (Product.description.ilike(like)))
        )
        base = base.where(cond)
        count_stmt = count_stmt.where(cond)
    if status == "active":
        base = base.where(Product.is_active.is_(True))
        count_stmt = count_stmt.where(Product.is_active.is_(True))
    if status == "inactive":
        base = base.where(Product.is_active.is_(False))
        count_stmt = count_stmt.where(Product.is_active.is_(False))
    if category_id is not None:
        in_category = exists(
            select(1)
            .select_from(product_categories)
            .where(product_categories.c.product_id == Product.id)
            .where(product_categories.c.category_id == category_id)
        )
        base = base.where(in_category)
        count_stmt = count_stmt.where(in_category)
    if min_price is not None:
        base = base.where(Product.price_max >= min_price)
        count_stmt = count_stmt.where(Product.price_max >= min_price)
    if max_price is not None:
        base = base.where(Product.price_min <= max_price)
        count_stmt = count_stmt.where(Product.price_min <= max_price)
    if in_stock is True:
        in_stock_subq = (
            select(1)
            .select_from(Variant)
            .join(InventoryItem, InventoryItem.variant_id == Variant.id)
            .where(Variant.product_id == Product.id)
            .where(InventoryItem.stocks > 0)
        )
        in_stock_exists = exists(in_stock_subq)
        base = base.where(in_stock_exists)
        count_stmt = count_stmt.where(in_stock_exists)

    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0

    stmt = base.order_by(Product.id.desc()).offset(skip).limit(limit)
    result = await db.execute(stmt)
    items = list(result.scalars().all())
    return items, total


async def get_product(db: AsyncSession, product_id: int) -> Product | None:
    result = await db.execute(
        select(Product)
        .options(
            selectinload(Product.variants).selectinload(Variant.inventory),
            selectinload(Product.images),
            selectinload(Product.categories),
        )
        .where(Product.id == product_id)
    )
    return result.scalar_one_or_none()


async def get_variant(db: AsyncSession, variant_id: int) -> Variant | None:
    """Load variant with inventory for serialization (VariantOut)."""
    result = await db.execute(
        select(Variant)
        .options(selectinload(Variant.inventory))
        .where(Variant.id == variant_id)
    )
    return result.scalar_one_or_none()


async def variant_code_exists(db: AsyncSession, variant_code: str, exclude_variant_id: int | None = None) -> bool:
    """Return True if a variant with this variant_code already exists (optionally excluding one variant id)."""
    stmt = select(Variant.id).where(Variant.variant_code == variant_code)
    if exclude_variant_id is not None:
        stmt = stmt.where(Variant.id != exclude_variant_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none() is not None


async def create_product(db: AsyncSession, payload) -> Product:
    product_fields = payload.model_dump(exclude={"variants", "images", "initial_stocks", "low_stock_threshold", "category_ids", "price"})
    p = Product(**product_fields)
    db.add(p)
    await db.flush()
    category_ids = getattr(payload, "category_ids", None) or []
    if category_ids:
        # Use association table directly to avoid lazy load on p.categories (MissingGreenlet in async)
        result = await db.execute(select(Category.id).where(Category.id.in_(category_ids)))
        valid_ids = [r[0] for r in result.all()]
        if valid_ids:
            await db.execute(
                product_categories.insert(),
                [{"product_id": p.id, "category_id": cid} for cid in valid_ids],
            )
        await db.flush()

    for img in getattr(payload, "images", []) or []:
        im = ProductImage(product_id=p.id, url=img.url, sort_order=img.sort_order)
        db.add(im)
    await db.flush()

    if payload.variants:
        for v in payload.variants:
            variant_fields = v.model_dump(exclude=INVENTORY_EXCLUDE)
            variant = Variant(**variant_fields, product_id=p.id)
            db.add(variant)
            await db.flush()
            await _ensure_inventory_for_variant(db, variant.id, v)
    else:
        default_variant = Variant(
            variant_code=f"{payload.product_code}{DEFAULT_VARIANT_SUFFIX}",
            sku=f"{payload.sku}{DEFAULT_VARIANT_SUFFIX}",
            name=payload.name,
            size=None,
            color=None,
            price=payload.price,
            cost=payload.cost,
            product_id=p.id,
        )
        db.add(default_variant)
        await db.flush()
        inv_payload = SimpleNamespace(
            stocks=payload.initial_stocks if payload.initial_stocks is not None else 0,
            low_stock_threshold=payload.low_stock_threshold if payload.low_stock_threshold is not None else 5,
            description=None,
        )
        await _ensure_inventory_for_variant(db, default_variant.id, inv_payload)

    await _recalc_product_price_range(db, p.id)
    await db.commit()
    # Return product with variants and inventory loaded for serialization (avoid lazy load)
    return await get_product(db, p.id)


async def update_product(db: AsyncSession, product: Product, payload) -> Product:
    data = _payload_to_update_dict(payload)
    for k, v in data.items():
        setattr(product, k, v)
    if hasattr(payload, "model_fields_set") and "category_ids" in payload.model_fields_set:
        category_ids = getattr(payload, "category_ids", None) or []
        # Use association table directly to avoid lazy load on product.categories (MissingGreenlet in async)
        await db.execute(delete(product_categories).where(product_categories.c.product_id == product.id))
        if category_ids:
            result = await db.execute(select(Category.id).where(Category.id.in_(category_ids)))
            valid_ids = [r[0] for r in result.all()]
            if valid_ids:
                await db.execute(
                    product_categories.insert(),
                    [{"product_id": product.id, "category_id": cid} for cid in valid_ids],
                )
    await db.commit()
    await db.refresh(product)
    # Return with variants/inventory loaded for serialization
    return await get_product(db, product.id)


async def delete_product(db: AsyncSession, product: Product) -> None:
    await db.delete(product)
    await db.commit()


async def _ensure_inventory_for_variant(
    db: AsyncSession,
    variant_id: int,
    payload,
    *,
    default_stocks: int = 0,
    default_threshold: int = 5,
) -> InventoryItem:
    stocks = getattr(payload, "stocks", None)
    if stocks is None:
        stocks = default_stocks
    low_stock_threshold = getattr(payload, "low_stock_threshold", None) or default_threshold
    description = getattr(payload, "description", None)
    item = InventoryItem(
        variant_id=variant_id,
        stocks=stocks,
        low_stock_threshold=low_stock_threshold,
        description=description,
    )
    db.add(item)
    await db.flush()
    return item


async def add_variant(db: AsyncSession, product_id: int, payload) -> Variant:
    # Load product and variants first so we can exclude the default placeholder when checking duplicates.
    product_result = await db.execute(
        select(Product).where(Product.id == product_id).options(selectinload(Product.variants))
    )
    product = product_result.scalar_one_or_none()
    # If product has only the default placeholder variant, we will replace it; exclude it from duplicate check.
    exclude_variant_id: int | None = None
    if len(product.variants) == 1:
        default = product.variants[0]
        if default.variant_code == f"{product.product_code}{DEFAULT_VARIANT_SUFFIX}":
            exclude_variant_id = default.id

    if await variant_code_exists(db, payload.variant_code, exclude_variant_id=exclude_variant_id):
        raise ValueError("variant_code already in use")

    # If product has only the default placeholder variant, replace it so we end up with one variant (and one inventory entry).
    if len(product.variants) == 1:
        default = product.variants[0]
        if default.variant_code == f"{product.product_code}{DEFAULT_VARIANT_SUFFIX}":
            await db.delete(default)
            await db.flush()
            db.expire(product, ["variants"])  # so next load of product gets fresh variant list

    variant_fields = payload.model_dump(exclude=INVENTORY_EXCLUDE)
    v = Variant(**variant_fields, product_id=product_id)
    db.add(v)
    await db.flush()
    await _ensure_inventory_for_variant(db, v.id, payload)
    await _recalc_product_price_range(db, product_id)
    await db.commit()
    return await get_variant(db, v.id)


async def update_variant(db: AsyncSession, variant: Variant, **fields) -> Variant:
    # If variant_code is being changed, check it's not taken by another variant.
    if "variant_code" in fields and fields["variant_code"] is not None:
        if await variant_code_exists(db, fields["variant_code"], exclude_variant_id=variant.id):
            raise ValueError("variant_code already in use")
    for k, v in fields.items():
        if v is not None:
            setattr(variant, k, v)
    await _recalc_product_price_range(db, variant.product_id)
    await db.commit()
    return await get_variant(db, variant.id)


async def delete_variant(db: AsyncSession, variant: Variant) -> None:
    result = await db.execute(
        select(Variant).where(Variant.product_id == variant.product_id)
    )
    count = len(result.scalars().all())
    if count <= 1:
        raise ValueError("Cannot delete the last variant of a product. Every product must have at least one variant.")
    product_id = variant.product_id
    await db.delete(variant)
    await db.flush()
    await _recalc_product_price_range(db, product_id)
    await db.commit()


async def add_product_image(db: AsyncSession, product_id: int, url: str, sort_order: int = 0) -> ProductImage:
    im = ProductImage(product_id=product_id, url=url, sort_order=sort_order)
    db.add(im)
    await db.commit()
    await db.refresh(im)
    return im


async def get_product_image(db: AsyncSession, product_id: int, image_id: int) -> ProductImage | None:
    result = await db.execute(
        select(ProductImage).where(
            ProductImage.id == image_id,
            ProductImage.product_id == product_id,
        )
    )
    return result.scalar_one_or_none()


async def delete_product_image(db: AsyncSession, image: ProductImage) -> None:
    await db.delete(image)
    await db.commit()
