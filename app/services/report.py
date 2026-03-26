"""Report service: sales, orders, products, inventory, customers, analytics."""

from datetime import date
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.crud import report as report_crud


def cache_key(name: str, **params: Any) -> str:
    parts = [f"report:{name}"]
    for k, v in sorted(params.items()):
        parts.append(f"{k}={v}")
    return ":".join(parts)


class ReportService:
    """Orchestrates report CRUD; caching is left to the route layer."""

    @staticmethod
    async def sales_report(
        db: AsyncSession,
        range: str = "monthly",
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict:
        return await report_crud.sales_report(db, range=range, start_date=start_date, end_date=end_date)

    @staticmethod
    async def orders_report(
        db: AsyncSession,
        status: str | None = None,
        range: str = "monthly",
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict:
        return await report_crud.orders_report(
            db, status=status, range=range, start_date=start_date, end_date=end_date
        )

    @staticmethod
    async def orders_stats(
        db: AsyncSession,
        statuses: list[str] | None = None,
        group_by: str = "day",
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict:
        return await report_crud.orders_stats(
            db,
            statuses=statuses,
            group_by=group_by,
            start_date=start_date,
            end_date=end_date,
        )

    @staticmethod
    async def products_report(
        db: AsyncSession,
        range: str = "monthly",
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict:
        return await report_crud.products_report(db, range=range, start_date=start_date, end_date=end_date)

    @staticmethod
    async def inventory_report(db: AsyncSession) -> dict:
        return await report_crud.inventory_report(db)

    @staticmethod
    async def customers_report(
        db: AsyncSession,
        range: str = "monthly",
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict:
        return await report_crud.customers_report(db, range=range, start_date=start_date, end_date=end_date)

    @staticmethod
    async def analytics_report(
        db: AsyncSession,
        range: str = "monthly",
        start_date: date | None = None,
        end_date: date | None = None,
        top_limit: int = 10,
        granularity: str = "daily",
    ) -> dict:
        return await report_crud.analytics_report(
            db,
            range=range,
            start_date=start_date,
            end_date=end_date,
            top_limit=top_limit,
            granularity=granularity,
        )
