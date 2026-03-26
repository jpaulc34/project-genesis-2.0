"""Inventory service: list inventory and movements."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.crud import inventory as inventory_crud
from app.schemas.inventory import InventoryListOut, InventoryMovementOut


class InventoryService:
    """Orchestrates inventory list and movements (read-only here; adjust/patch are in product/order flow)."""

    @staticmethod
    async def list_inventory(
        db: AsyncSession,
        *,
        low_stock: bool | None = None,
        product_id: int | None = None,
        variant_id: int | None = None,
        q: str | None = None,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[InventoryListOut], int]:
        items, total = await inventory_crud.list_inventory(
            db,
            low_stock=low_stock,
            product_id=product_id,
            variant_id=variant_id,
            q=q,
            skip=skip,
            limit=limit,
        )
        out = [InventoryListOut.model_validate(i) for i in items]
        return out, total

    @staticmethod
    async def list_movements(
        db: AsyncSession,
        *,
        variant_id: int | None = None,
        movement_type: str | None = None,
        reference_type: str | None = None,
        reference_id: int | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[InventoryMovementOut], int]:
        items, total = await inventory_crud.list_movements(
            db,
            variant_id=variant_id,
            movement_type=movement_type,
            reference_type=reference_type,
            reference_id=reference_id,
            skip=skip,
            limit=limit,
        )
        out = [InventoryMovementOut.model_validate(m) for m in items]
        return out, total
