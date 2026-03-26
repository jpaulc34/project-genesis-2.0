"""Product service: list, create, update, delete products and variants."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import (
    get_async,
    set_async,
    delete_async,
    invalidate_products_async,
    invalidate_dashboard_async,
)
from app.core.config import settings
from app.crud import product as product_crud
from app.crud import inventory as inventory_crud
from app.models.product import Product, Variant
from app.schemas.common import PaginatedResponse
from app.schemas.product import (
    ProductCreate,
    ProductOut,
    ProductUpdate,
    VariantCreate,
    VariantOut,
    ProductImageCreate,
    ProductImageOut,
)
from app.schemas.inventory import InventoryOut, InventoryAdjust, InventoryPatch


class ProductService:
    """Orchestrates product operations: CRUD + cache."""

    @staticmethod
    def _attach_variant_options(p: ProductOut) -> None:
        """Populate product-level option_types/options from per-variant options."""
        if not p.variants:
            return

        option_keys: set[str] = set()
        values_map: dict[str, set[str]] = {}

        for v in p.variants:
            if not v.options:
                continue
            for key, value in v.options.items():
                option_keys.add(key)
                values_map.setdefault(key, set()).add(str(value))

        if not option_keys:
            return

        p.option_types = sorted(option_keys)
        p.options = {k: sorted(list(vals)) for k, vals in values_map.items()}

    @staticmethod
    async def list_products(
        db: AsyncSession,
        *,
        q: str | None = None,
        status: str | None = None,
        category_id: int | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        in_stock: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[ProductOut]:
        page_size = min(page_size, 100)
        cache_key = f"products:list:{q or ''}:{status or ''}:{category_id or ''}:{min_price}:{max_price}:{in_stock}:{page}:{page_size}"
        cached = await get_async(cache_key)
        if cached is not None:
            return cached

        skip = (page - 1) * page_size
        items, total = await product_crud.list_products(
            db,
            q=q,
            status=status,
            category_id=category_id,
            min_price=min_price,
            max_price=max_price,
            in_stock=in_stock,
            skip=skip,
            limit=page_size,
        )
        total_pages = (total + page_size - 1) // page_size if page_size else 0
        results = [ProductOut.model_validate(p) for p in items]
        for prod in results:
            ProductService._attach_variant_options(prod)

        resp = PaginatedResponse(
            results=results,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
        await set_async(cache_key, resp.model_dump(mode="json"))
        return resp

    @staticmethod
    async def get_product(db: AsyncSession, product_id: int) -> ProductOut | None:
        cache_key = f"product:{product_id}"
        if settings.ENV != "test":
            cached = await get_async(cache_key)
            if cached is not None:
                return ProductOut.model_validate(cached)

        p = await product_crud.get_product(db, product_id)
        if not p:
            return None
        resp = ProductOut.model_validate(p)
        ProductService._attach_variant_options(resp)
        if settings.ENV != "test":
            await set_async(cache_key, resp.model_dump(mode="json"))
        return resp

    @staticmethod
    async def create_product(db: AsyncSession, payload: ProductCreate) -> ProductOut:
        created = await product_crud.create_product(db, payload)
        await invalidate_products_async()
        resp = ProductOut.model_validate(created)
        ProductService._attach_variant_options(resp)
        return resp

    @staticmethod
    async def update_product(
        db: AsyncSession,
        product_id: int,
        payload: ProductUpdate,
    ) -> ProductOut | None:
        p = await product_crud.get_product(db, product_id)
        if not p:
            return None
        updated = await product_crud.update_product(db, p, payload)
        await invalidate_products_async()
        resp = ProductOut.model_validate(updated)
        ProductService._attach_variant_options(resp)
        return resp

    @staticmethod
    async def delete_product(db: AsyncSession, product_id: int) -> bool:
        p = await product_crud.get_product(db, product_id)
        if not p:
            return False
        await product_crud.delete_product(db, p)
        await delete_async(f"product:{product_id}")
        await invalidate_products_async()
        return True

    @staticmethod
    async def add_image(
        db: AsyncSession,
        product_id: int,
        payload: ProductImageCreate,
    ) -> ProductImageOut | None:
        created = await product_crud.add_product_image(
            db, product_id, payload.url, payload.sort_order
        )
        if not created:
            return None
        await invalidate_products_async()
        return ProductImageOut.model_validate(created)

    @staticmethod
    async def delete_image(
        db: AsyncSession,
        product_id: int,
        image_id: int,
    ) -> bool:
        im = await product_crud.get_product_image(db, product_id, image_id)
        if not im:
            return False
        await product_crud.delete_product_image(db, im)
        await invalidate_products_async()
        return True

    @staticmethod
    async def add_variant(
        db: AsyncSession,
        product_id: int,
        payload: VariantCreate,
    ) -> VariantOut | None:
        p = await product_crud.get_product(db, product_id)
        if not p:
            return None
        created = await product_crud.add_variant(db, product_id, payload)
        await invalidate_products_async()
        return VariantOut.model_validate(created)

    @staticmethod
    async def update_variant(
        db: AsyncSession,
        product_id: int,
        variant_id: int,
        payload: VariantCreate,
    ) -> VariantOut | None:
        result = await db.execute(
            select(Variant).where(
                Variant.id == variant_id,
                Variant.product_id == product_id,
            )
        )
        v = result.scalar_one_or_none()
        if not v:
            return None
        variant_fields = payload.model_dump(exclude=product_crud.INVENTORY_EXCLUDE)
        updated = await product_crud.update_variant(db, v, **variant_fields)
        await invalidate_products_async()
        return VariantOut.model_validate(updated)

    @staticmethod
    async def delete_variant(
        db: AsyncSession,
        product_id: int,
        variant_id: int,
    ) -> bool:
        result = await db.execute(
            select(Variant).where(
                Variant.id == variant_id,
                Variant.product_id == product_id,
            )
        )
        v = result.scalar_one_or_none()
        if not v:
            return False
        try:
            await product_crud.delete_variant(db, v)
        except ValueError:
            raise
        await invalidate_products_async()
        return True

    @staticmethod
    async def adjust_inventory(
        db: AsyncSession,
        product_id: int,
        variant_id: int,
        payload: InventoryAdjust,
        *,
        user_id: int | None = None,
    ) -> InventoryOut | None:
        result = await db.execute(
            select(Variant).where(
                Variant.id == variant_id,
                Variant.product_id == product_id,
            )
        )
        v = result.scalar_one_or_none()
        if not v:
            return None
        item = await inventory_crud.adjust_stocks(
            db,
            variant_id,
            payload.stocks_delta,
            movement_type="adjustment",
            notes=f"Manual adjust: {payload.stocks_delta}",
            created_by_id=user_id,
        )
        await invalidate_products_async()
        await invalidate_dashboard_async()
        return InventoryOut.model_validate(item)

    @staticmethod
    async def list_variants(db: AsyncSession, product_id: int) -> list[VariantOut] | None:
        """Return variants for a product. None if product not found."""
        p = await ProductService.get_product(db, product_id)
        return p.variants if p else None

    @staticmethod
    async def patch_inventory(
        db: AsyncSession,
        product_id: int,
        variant_id: int,
        payload: InventoryPatch,
    ) -> InventoryOut | None:
        result = await db.execute(
            select(Variant).where(
                Variant.id == variant_id,
                Variant.product_id == product_id,
            )
        )
        v = result.scalar_one_or_none()
        if not v:
            return None
        item = await inventory_crud.patch_inventory(
            db,
            variant_id,
            low_stock_threshold=payload.low_stock_threshold,
            description=payload.description,
        )
        if not item:
            return None
        await invalidate_products_async()
        await invalidate_dashboard_async()
        return InventoryOut.model_validate(item)
