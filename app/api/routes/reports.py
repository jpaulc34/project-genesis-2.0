import csv
import io
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.core.cache import get_async, set_async, REPORT_CACHE_TTL
from app.services import ReportService
from app.schemas.report import (
    SalesReport,
    OrdersReport,
    ProductsReport,
    InventoryReport,
    CustomersReport,
    AnalyticsReport,
)
router = APIRouter(prefix="/reports", dependencies=[Depends(require_permission("reports", write=False))])


def _cache_key(name: str, **params: Any) -> str:
    parts = [f"report:{name}"]
    for k, v in sorted(params.items()):
        parts.append(f"{k}={v}")
    return ":".join(parts)


def _to_csv(data: dict, rows_key: str, fieldnames: list[str]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in data.get(rows_key, []):
        writer.writerow(row)
    return buf.getvalue()


ReportRange = Literal["monthly", "yearly"]
ReportFormat = Literal["json", "csv"]
OrderStatusFilter = Literal["ACTIVE", "COMPLETED", "CANCELLED", "REFUNDED"]


@router.get("/sales", response_model=SalesReport)
async def sales(
    range: ReportRange = Query("monthly", description="monthly or yearly when no dates given"),
    start_date: date | None = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: date | None = Query(None, description="End date (YYYY-MM-DD)"),
    format: ReportFormat = Query("json", description="json or csv"),
    db: AsyncSession = Depends(get_db),
):
    key = _cache_key("sales", range=range, start_date=str(start_date or ""), end_date=str(end_date or ""))
    if format == "json":
        cached = await get_async(key)
        if cached is not None:
            return cached
    data = await ReportService.sales_report(db, range=range, start_date=start_date, end_date=end_date)
    if format == "json":
        out = SalesReport.model_validate(data)
        await set_async(key, out.model_dump(mode="json"), ttl=REPORT_CACHE_TTL)
        return out
    # CSV: one row summary
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["range", "start_date", "end_date", "total_income", "total_sales", "total_profit"])
    writer.writerow([
        data.get("range", ""),
        data.get("start_date", ""),
        data.get("end_date", ""),
        data.get("total_income", 0),
        data.get("total_sales", 0),
        data.get("total_profit", 0),
    ])
    return Response(content=buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=sales_report.csv"})


@router.get("/orders", response_model=OrdersReport)
async def orders(
    range: ReportRange = Query("monthly"),
    status: OrderStatusFilter | None = Query(None),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    format: ReportFormat = Query("json"),
    db: AsyncSession = Depends(get_db),
):
    key = _cache_key("orders", range=range, status=status or "", start_date=str(start_date or ""), end_date=str(end_date or ""))
    if format == "json":
        cached = await get_async(key)
        if cached is not None:
            return cached
    data = await ReportService.orders_report(db, status=status, range=range, start_date=start_date, end_date=end_date)
    if format == "json":
        out = OrdersReport.model_validate(data)
        await set_async(key, out.model_dump(mode="json"), ttl=REPORT_CACHE_TTL)
        return out
    fieldnames = ["id", "order_no", "status", "total", "created_at", "completed_at"]
    csv_content = _to_csv(data, "orders", fieldnames)
    return Response(content=csv_content, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=orders_report.csv"})


@router.get("/products", response_model=ProductsReport)
async def products(
    range: ReportRange = Query("monthly"),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    format: ReportFormat = Query("json"),
    db: AsyncSession = Depends(get_db),
):
    key = _cache_key("products", range=range, start_date=str(start_date or ""), end_date=str(end_date or ""))
    if format == "json":
        cached = await get_async(key)
        if cached is not None:
            return cached
    data = await ReportService.products_report(db, range=range, start_date=start_date, end_date=end_date)
    if format == "json":
        out = ProductsReport.model_validate(data)
        await set_async(key, out.model_dump(mode="json"), ttl=REPORT_CACHE_TTL)
        return out
    csv_content = _to_csv(data, "products", ["product_id", "name", "units_sold", "revenue", "profit"])
    return Response(content=csv_content, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=products_report.csv"})


@router.get("/inventory", response_model=InventoryReport)
async def inventory(
    format: ReportFormat = Query("json"),
    db: AsyncSession = Depends(get_db),
):
    key = _cache_key("inventory")
    if format == "json":
        cached = await get_async(key)
        if cached is not None:
            return cached
    data = await ReportService.inventory_report(db)
    if format == "json":
        out = InventoryReport.model_validate(data)
        await set_async(key, out.model_dump(mode="json"), ttl=REPORT_CACHE_TTL)
        return out
    fieldnames = ["variant_id", "product_id", "product_code", "name", "category", "variant_name", "stocks", "low_stock_threshold", "is_low_stock", "value_at_cost"]
    csv_content = _to_csv(data, "items", fieldnames)
    return Response(content=csv_content, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=inventory_report.csv"})


@router.get("/customers", response_model=CustomersReport)
async def customers(
    range: ReportRange = Query("monthly"),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    format: ReportFormat = Query("json"),
    db: AsyncSession = Depends(get_db),
):
    key = _cache_key("customers", range=range, start_date=str(start_date or ""), end_date=str(end_date or ""))
    if format == "json":
        cached = await get_async(key)
        if cached is not None:
            return cached
    data = await ReportService.customers_report(db, range=range, start_date=start_date, end_date=end_date)
    if format == "json":
        out = CustomersReport.model_validate(data)
        await set_async(key, out.model_dump(mode="json"), ttl=REPORT_CACHE_TTL)
        return out
    csv_content = _to_csv(data, "customers", ["customer_id", "name", "customer_type", "order_count", "total_sales", "total_discount"])
    return Response(content=csv_content, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=customers_report.csv"})


ReportGranularity = Literal["daily", "monthly", "yearly"]


@router.get("/analytics", response_model=AnalyticsReport)
async def analytics(
    range: ReportRange = Query("monthly"),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    granularity: ReportGranularity = Query("daily", description="Time buckets for graph: daily, monthly, yearly"),
    top_limit: int = Query(10, ge=1, le=100, description="Number of top products to return"),
    format: ReportFormat = Query("json"),
    db: AsyncSession = Depends(get_db),
):
    key = _cache_key(
        "analytics",
        range=range,
        start_date=str(start_date or ""),
        end_date=str(end_date or ""),
        granularity=granularity,
        top_limit=top_limit,
    )
    if format == "json":
        cached = await get_async(key)
        if cached is not None:
            return cached
    data = await ReportService.analytics_report(
        db,
        range=range,
        start_date=start_date,
        end_date=end_date,
        top_limit=top_limit,
        granularity=granularity,
    )
    if format == "json":
        out = AnalyticsReport.model_validate(data)
        await set_async(key, out.model_dump(mode="json"), ttl=REPORT_CACHE_TTL)
        return out
    # CSV: summary, time_series, daily (if any), top_products, revenue_by_category
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "type", "order_count", "total_sales", "total_profit", "profit_margin_pct", "average_order_value",
        "period", "period_end", "date", "product_id", "name", "units_sold", "revenue", "profit",
        "category_id", "category_name",
    ])
    summary = data.get("summary", {})
    writer.writerow([
        "summary",
        summary.get("order_count", 0),
        summary.get("total_sales", 0),
        summary.get("total_profit", 0),
        summary.get("profit_margin_pct") or "",
        summary.get("average_order_value", 0),
        "", "", "", "", "", "", "", "", "", "",
    ])
    for t in data.get("time_series", []):
        writer.writerow([
            "time_series",
            t.get("order_count", 0),
            "", "", "", "",
            t.get("period", ""),
            t.get("period_end") or "",
            "", "", "", t.get("revenue", 0), t.get("profit", 0), "", "", "",
        ])
    for d in data.get("daily", []):
        writer.writerow([
            "daily",
            d.get("order_count", 0),
            d.get("sales", 0),
            d.get("profit", 0),
            "", "",
            "", "", d.get("date", ""),
            "", "", "", "", "", "", "",
        ])
    for p in data.get("top_products", []):
        writer.writerow([
            "top_product", "", "", "", "", "", "", "", "", p.get("product_id", ""), p.get("name", ""),
            p.get("units_sold", 0), p.get("revenue", 0), "", "", "", "",
        ])
    for c in data.get("revenue_by_category", []):
        writer.writerow([
            "category", "", "", "", "", "", "", "", "", "", "", c.get("units_sold", 0), c.get("revenue", 0),
            c.get("category_id", ""), c.get("category_name", ""),
        ])
    return Response(content=buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=analytics_report.csv"})
