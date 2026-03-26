"""Dashboard service: summary and low-stock with optional cache."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import get_async, set_async
from app.crud import dashboard as dashboard_crud
from app.schemas.dashboard import DashboardSummary


class DashboardService:
    """Orchestrates dashboard data; delegates cache to caller or uses cache helpers."""

    @staticmethod
    async def get_summary_cached(db: AsyncSession) -> DashboardSummary:
        """Return summary, using Redis cache when available."""
        cached = await get_async("dashboard:summary")
        if cached is not None:
            return cached
        data = await dashboard_crud.summary(db)
        await set_async("dashboard:summary", data)
        return DashboardSummary.model_validate(data)

    @staticmethod
    async def get_summary(db: AsyncSession) -> DashboardSummary:
        """Return summary without cache."""
        data = await dashboard_crud.summary(db)
        return DashboardSummary.model_validate(data)

    @staticmethod
    async def get_low_stock_cached(db: AsyncSession) -> dict:
        """Return low-stock items with variant/product info, using Redis cache when available."""
        cached = await get_async("dashboard:low_stock")
        if cached is not None:
            return cached
        items = await dashboard_crud.low_stock(db)
        data = {
            "items": [
                {
                    "id": i.id,
                    "variant_id": i.variant_id,
                    "stocks": i.stocks,
                    "low_stock_threshold": i.low_stock_threshold,
                    "variant_name": i.variant.name if i.variant else None,
                    "product_id": i.variant.product_id if i.variant else None,
                    "product_name": i.variant.product.name if i.variant and i.variant.product else None,
                }
                for i in items
            ]
        }
        await set_async("dashboard:low_stock", data)
        return data

    @staticmethod
    async def get_low_stock(db: AsyncSession) -> dict:
        """Return low-stock items without cache."""
        items = await dashboard_crud.low_stock(db)
        return {
            "items": [
                {
                    "id": i.id,
                    "variant_id": i.variant_id,
                    "stocks": i.stocks,
                    "low_stock_threshold": i.low_stock_threshold,
                    "variant_name": i.variant.name if i.variant else None,
                    "product_id": i.variant.product_id if i.variant else None,
                    "product_name": i.variant.product.name if i.variant and i.variant.product else None,
                }
                for i in items
            ]
        }
