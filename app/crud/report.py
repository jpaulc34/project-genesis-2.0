from calendar import monthrange
from datetime import date, datetime, timedelta, timezone
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.order import Order
from app.models.order_status import OrderStatus
from app.models.order_item import OrderItem
from app.models.product import Product, Variant, product_categories
from app.models.category import Category
from app.models.inventory import InventoryItem
from app.models.customer import Customer

# Stable order for by_status in order stats (same order for every response).
ORDER_STATS_STATUS_ORDER = ("ACTIVE", "COMPLETED", "CANCELLED", "REFUNDED")


def _report_dates(
    range: str = "monthly",
    start_date: date | None = None,
    end_date: date | None = None,
) -> tuple[datetime, datetime]:
    now = datetime.now(timezone.utc)
    if start_date is not None and end_date is not None:
        start = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
        end = datetime.combine(end_date, datetime.max.time().replace(microsecond=0), tzinfo=timezone.utc)
        if end > now:
            end = now
        return start, end
    if range == "yearly":
        start = now - timedelta(days=365)
    else:
        start = now - timedelta(days=30)
    return start, now


async def sales_report(
    db: AsyncSession,
    range: str = "monthly",
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict:
    start, end = _report_dates(range, start_date, end_date)
    result = await db.execute(
        select(Order)
        .join(Order.status_relation)
        .where(
            OrderStatus.code == "COMPLETED",
            Order.completed_at >= start,
            Order.completed_at <= end,
        )
    )
    completed = result.scalars().all()
    order_ids = [o.id for o in completed]
    if not order_ids:
        return {
            "range": range,
            "start_date": start.date().isoformat() if start else None,
            "end_date": end.date().isoformat() if end else None,
            "total_income": 0.0,
            "total_sales": 0.0,
            "total_profit": 0.0,
        }
    total_result = await db.execute(
        select(func.coalesce(func.sum(Order.total), 0.0)).where(Order.id.in_(order_ids))
    )
    total_sales = total_result.scalar() or 0.0
    profit_result = await db.execute(
        select(
            func.sum((OrderItem.unit_price - OrderItem.unit_cost) * OrderItem.quantity).label("profit"),
        ).where(OrderItem.order_id.in_(order_ids))
    )
    total_profit = float(profit_result.scalar() or 0.0)
    return {
        "range": range,
        "start_date": start.date().isoformat() if start else None,
        "end_date": end.date().isoformat() if end else None,
        "total_income": float(total_sales),
        "total_sales": float(total_sales),
        "total_profit": total_profit,
    }


async def orders_report(
    db: AsyncSession,
    status: str | None = None,
    range: str = "monthly",
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict:
    start, end = _report_dates(range, start_date, end_date)
    stmt = select(Order).where(
        Order.created_at >= start,
        Order.created_at <= end,
    )
    if status:
        stmt = stmt.join(Order.status_relation).where(OrderStatus.code == status)
    else:
        stmt = stmt.options(joinedload(Order.status_relation))
    stmt = stmt.order_by(Order.created_at.desc())
    result = await db.execute(stmt)
    orders = result.unique().scalars().all()
    total_count = len(orders)
    completed = [o for o in orders if o.status == "COMPLETED"]
    total_sales = sum(o.total for o in completed)
    return {
        "range": range,
        "start_date": start.date().isoformat() if start else None,
        "end_date": end.date().isoformat() if end else None,
        "status_filter": status,
        "total_count": total_count,
        "total_sales": float(total_sales),
        "orders": [
            {
                "id": o.id,
                "order_no": o.order_no,
                "status": o.status,
                "total": float(o.total),
                "created_at": o.created_at.isoformat() if o.created_at else None,
                "completed_at": o.completed_at.isoformat() if o.completed_at else None,
            }
            for o in orders
        ],
    }


async def orders_stats(
    db: AsyncSession,
    statuses: list[str] | None = None,
    group_by: str = "day",
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict:
    """Aggregate order counts and sales by time bucket within a date range."""
    now = datetime.now(timezone.utc)
    if start_date is not None:
        start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
    else:
        start_dt = now - timedelta(days=30)
    if end_date is not None:
        end_dt = datetime.combine(end_date, datetime.max.time().replace(microsecond=0), tzinfo=timezone.utc)
    else:
        end_dt = now
    if end_dt > now:
        end_dt = now
    if end_dt < start_dt:
        start_dt, end_dt = end_dt, start_dt

    period_expr = func.date(Order.created_at)
    if group_by == "month":
        period_expr = func.date_trunc("month", Order.created_at)
    elif group_by == "year":
        period_expr = func.date_trunc("year", Order.created_at)
    elif group_by == "quarter":
        period_expr = func.date_trunc("quarter", Order.created_at)

    ts_inner = (
        select(
            period_expr.label("period_ts"),
            Order.id.label("oid"),
            Order.total.label("total"),
        )
        .select_from(Order)
        .join(Order.status_relation)
        .where(
            Order.created_at >= start_dt,
            Order.created_at <= end_dt,
        )
    )
    if statuses:
        ts_inner = ts_inner.where(OrderStatus.code.in_(statuses))
    ts_inner = ts_inner.subquery()

    stmt = (
        select(
            ts_inner.c.period_ts,
            func.count(func.distinct(ts_inner.c.oid)).label("order_count"),
            func.coalesce(func.sum(ts_inner.c.total), 0).label("total_sales"),
        )
        .select_from(ts_inner)
        .group_by(ts_inner.c.period_ts)
        .order_by(ts_inner.c.period_ts)
    )
    result = await db.execute(stmt)
    rows = result.all()

    buckets: list[dict] = []
    total_order_count = 0
    total_sales = 0.0

    for r in rows:
        ts = r.period_ts
        if hasattr(ts, "date"):
            period_date = ts.date()
        else:
            period_date = ts
        period_start = period_date.isoformat()

        if group_by == "day":
            period_end = None
        elif group_by == "month":
            last = monthrange(period_date.year, period_date.month)[1]
            period_end = date(period_date.year, period_date.month, last).isoformat()
        elif group_by == "year":
            period_end = date(period_date.year, 12, 31).isoformat()
        elif group_by == "quarter":
            quarter = (period_date.month - 1) // 3 + 1
            end_month = quarter * 3
            last = monthrange(period_date.year, end_month)[1]
            period_end = date(period_date.year, end_month, last).isoformat()
        else:
            period_end = None

        count = int(r.order_count)
        sales = float(r.total_sales or 0.0)
        total_order_count += count
        total_sales += sales
        buckets.append(
            {
                "period": period_start,
                "period_end": period_end,
                "order_count": count,
                "total_sales": float(sales),
            }
        )

    # Per-status breakdown (same date range and status filter as buckets).
    # Include every status in canonical order, with 0 when none in range.
    by_status_stmt = (
        select(
            OrderStatus.code,
            func.count(Order.id).label("order_count"),
            func.coalesce(func.sum(Order.total), 0).label("total_sales"),
        )
        .select_from(Order)
        .join(Order.status_relation)
        .where(
            Order.created_at >= start_dt,
            Order.created_at <= end_dt,
        )
    )
    if statuses:
        by_status_stmt = by_status_stmt.where(OrderStatus.code.in_(statuses))
    by_status_stmt = by_status_stmt.group_by(OrderStatus.code)
    by_status_result = await db.execute(by_status_stmt)
    by_status_map = {
        r.code: {"order_count": int(r.order_count), "total_sales": float(r.total_sales or 0.0)}
        for r in by_status_result.all()
    }
    statuses_to_include = list(ORDER_STATS_STATUS_ORDER) if statuses is None else [s for s in ORDER_STATS_STATUS_ORDER if s in statuses]
    by_status = [
        {
            "status": code,
            "order_count": by_status_map.get(code, {}).get("order_count", 0),
            "total_sales": by_status_map.get(code, {}).get("total_sales", 0.0),
        }
        for code in statuses_to_include
    ]

    return {
        "group_by": group_by,
        "start_date": start_dt.date().isoformat(),
        "end_date": end_dt.date().isoformat(),
        "statuses": statuses or None,
        "total_order_count": total_order_count,
        "total_sales": float(total_sales),
        "by_status": by_status,
        "buckets": buckets,
    }


async def products_report(
    db: AsyncSession,
    range: str = "monthly",
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict:
    start, end = _report_dates(range, start_date, end_date)
    completed_subq = (
        select(Order.id)
        .join(Order.status_relation)
        .where(
            OrderStatus.code == "COMPLETED",
            Order.completed_at >= start,
            Order.completed_at <= end,
        )
    ).subquery()
    stmt = (
        select(
            OrderItem.product_id,
            OrderItem.name,
            func.sum(OrderItem.quantity).label("units_sold"),
            func.sum(OrderItem.line_total).label("revenue"),
            func.sum((OrderItem.unit_price - OrderItem.unit_cost) * OrderItem.quantity).label("profit"),
        )
        .where(OrderItem.order_id.in_(select(completed_subq)))
        .group_by(OrderItem.product_id, OrderItem.name)
    )
    result = await db.execute(stmt)
    rows = result.all()
    return {
        "range": range,
        "start_date": start.date().isoformat() if start else None,
        "end_date": end.date().isoformat() if end else None,
        "products": [
            {
                "product_id": r.product_id,
                "name": r.name,
                "units_sold": int(r.units_sold),
                "revenue": float(r.revenue),
                "profit": float(r.profit),
            }
            for r in rows
        ],
    }


async def inventory_report(db: AsyncSession) -> dict:
    result = await db.execute(
        select(InventoryItem)
        .options(
            joinedload(InventoryItem.variant).joinedload(Variant.product).joinedload(Product.categories),
        )
        .join(Variant, Variant.id == InventoryItem.variant_id)
        .join(Product, Product.id == Variant.product_id)
        .order_by(InventoryItem.stocks.asc())
    )
    items = result.unique().scalars().all()
    low_count = sum(1 for inv in items if inv.stocks <= inv.low_stock_threshold)
    total_value = 0.0
    out_items = []
    for inv in items:
        v = inv.variant
        p = v.product
        cost = v.cost if v.cost is not None else p.cost
        category_display = ", ".join(c.name for c in p.categories) if p.categories else "Uncategorized"
        out_items.append({
            "variant_id": inv.variant_id,
            "product_id": p.id,
            "product_code": p.product_code,
            "name": p.name,
            "category": category_display,
            "variant_name": v.name,
            "stocks": inv.stocks,
            "low_stock_threshold": inv.low_stock_threshold,
            "is_low_stock": inv.stocks <= inv.low_stock_threshold,
            "value_at_cost": round(inv.stocks * cost, 2),
        })
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_products": len(out_items),
        "low_stock_count": low_count,
        "total_quantity": sum(inv.stocks for inv in items),
        "total_value_at_cost": round(total_value, 2),
        "items": out_items,
    }


async def customers_report(
    db: AsyncSession,
    range: str = "monthly",
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict:
    """Sales by customer (order count, total sales, total discount) for customers with orders in period."""
    start, end = _report_dates(range, start_date, end_date)
    stmt = (
        select(
            Customer.id,
            Customer.name,
            Customer.customer_type,
            func.count(Order.id).label("order_count"),
            func.coalesce(func.sum(Order.total), 0).label("total_sales"),
            func.coalesce(func.sum(Order.discount_amount), 0).label("total_discount"),
        )
        .select_from(Order)
        .join(Order.status_relation)
        .join(Customer, Order.customer_id == Customer.id)
        .where(
            OrderStatus.code == "COMPLETED",
            Order.completed_at >= start,
            Order.completed_at <= end,
        )
        .group_by(Customer.id, Customer.name, Customer.customer_type)
    )
    result = await db.execute(stmt)
    rows = result.all()
    customers_list = [
        {
            "customer_id": r.id,
            "name": r.name,
            "customer_type": r.customer_type or "",
            "order_count": int(r.order_count),
            "total_sales": float(r.total_sales),
            "total_discount": float(r.total_discount),
        }
        for r in rows
    ]
    return {
        "range": range,
        "start_date": start.date().isoformat() if start else None,
        "end_date": end.date().isoformat() if end else None,
        "customers": customers_list,
    }


def _period_end(period_date: date, granularity: str) -> str | None:
    """Return last day of period (YYYY-MM-DD) for monthly/yearly; None for daily."""
    if granularity == "daily":
        return None
    if granularity == "monthly":
        last = monthrange(period_date.year, period_date.month)[1]
        return date(period_date.year, period_date.month, last).isoformat()
    if granularity == "yearly":
        return date(period_date.year, 12, 31).isoformat()
    return None


async def analytics_report(
    db: AsyncSession,
    range: str = "monthly",
    start_date: date | None = None,
    end_date: date | None = None,
    top_limit: int = 10,
    granularity: str = "daily",
) -> dict:
    """Aggregate analytics: summary (with AOV, profit), time_series (revenue/profit by period), top products, revenue by category."""
    start, end = _report_dates(range, start_date, end_date)
    completed_subq = (
        select(Order.id, Order.total, Order.completed_at)
        .join(Order.status_relation)
        .where(
            OrderStatus.code == "COMPLETED",
            Order.completed_at >= start,
            Order.completed_at <= end,
        )
    ).subquery()
    total_result = await db.execute(
        select(
            func.count(completed_subq.c.id).label("order_count"),
            func.coalesce(func.sum(completed_subq.c.total), 0).label("total_sales"),
        ).select_from(completed_subq)
    )
    row = total_result.one()
    order_count = int(row.order_count)
    total_sales = float(row.total_sales)
    average_order_value = total_sales / order_count if order_count else 0.0

    # Total profit from order items of completed orders
    profit_result = await db.execute(
        select(
            func.coalesce(
                func.sum((OrderItem.unit_price - OrderItem.unit_cost) * OrderItem.quantity),
                0,
            ).label("total_profit"),
        ).where(OrderItem.order_id.in_(select(completed_subq.c.id)))
    )
    total_profit = float(profit_result.scalar() or 0)
    profit_margin_pct = round((total_profit / total_sales * 100.0), 2) if total_sales else None

    # Previous period (same length, immediately before current range) for trend
    delta = end - start
    start_prev = start - delta
    end_prev = start
    prev_subq = (
        select(Order.id, Order.total)
        .join(Order.status_relation)
        .where(
            OrderStatus.code == "COMPLETED",
            Order.completed_at >= start_prev,
            Order.completed_at < end_prev,
        )
    ).subquery()
    prev_total = await db.execute(
        select(
            func.count(prev_subq.c.id).label("order_count"),
            func.coalesce(func.sum(prev_subq.c.total), 0).label("total_sales"),
        ).select_from(prev_subq)
    )
    prev_row = prev_total.one()
    prev_order_count = int(prev_row.order_count)
    prev_total_sales = float(prev_row.total_sales)
    prev_profit_result = await db.execute(
        select(
            func.coalesce(
                func.sum((OrderItem.unit_price - OrderItem.unit_cost) * OrderItem.quantity),
                0,
            ).label("total_profit"),
        ).where(OrderItem.order_id.in_(select(prev_subq.c.id)))
    )
    prev_total_profit = float(prev_profit_result.scalar() or 0)

    def _pct(current: float, previous: float) -> float | None:
        if previous == 0:
            return None
        return round((current - previous) / previous * 100.0, 2)

    previous_period = {
        "order_count": prev_order_count,
        "total_sales": round(prev_total_sales, 2),
        "total_profit": round(prev_total_profit, 2),
        "pct_change_orders": _pct(order_count, prev_order_count),
        "pct_change_sales": _pct(total_sales, prev_total_sales),
        "pct_change_profit": _pct(total_profit, prev_total_profit),
    }

    # Time series: use subquery so outer GROUP BY only references period_ts (avoids PG GroupingError on orders.completed_at)
    period_expr = func.date(Order.completed_at)
    if granularity == "monthly":
        period_expr = func.date_trunc("month", Order.completed_at)
    elif granularity == "yearly":
        period_expr = func.date_trunc("year", Order.completed_at)

    ts_inner = (
        select(
            period_expr.label("period_ts"),
            OrderItem.order_id.label("oid"),
            OrderItem.line_total.label("line_total"),
            ((OrderItem.unit_price - OrderItem.unit_cost) * OrderItem.quantity).label("item_profit"),
        )
        .select_from(OrderItem)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Order.status_relation)
        .where(
            OrderStatus.code == "COMPLETED",
            Order.completed_at >= start,
            Order.completed_at <= end,
        )
    ).subquery()
    ts_stmt = (
        select(
            ts_inner.c.period_ts,
            func.count(func.distinct(ts_inner.c.oid)).label("order_count"),
            func.coalesce(func.sum(ts_inner.c.line_total), 0).label("revenue"),
            func.coalesce(func.sum(ts_inner.c.item_profit), 0).label("profit"),
        )
        .select_from(ts_inner)
        .group_by(ts_inner.c.period_ts)
        .order_by(ts_inner.c.period_ts)
    )
    ts_result = await db.execute(ts_stmt)
    time_series_rows = ts_result.all()

    def _to_period_date(ts) -> date:
        if hasattr(ts, "date"):
            return ts.date()
        if isinstance(ts, date):
            return ts
        return datetime.fromisoformat(str(ts)).date() if ts else None

    time_series = []
    for r in time_series_rows:
        pdate = _to_period_date(r.period_ts)
        if pdate is None:
            continue
        period_str = pdate.isoformat()
        period_end_str = _period_end(pdate, granularity)
        time_series.append({
            "period": period_str,
            "period_end": period_end_str,
            "order_count": int(r.order_count),
            "revenue": round(float(r.revenue), 2),
            "profit": round(float(r.profit), 2),
        })

    # Daily buckets (legacy shape): when granularity is daily, derive from time_series
    if granularity == "daily":
        daily_buckets = [
            {
                "date": t["period"],
                "order_count": t["order_count"],
                "sales": t["revenue"],
                "profit": t["profit"],
            }
            for t in time_series
        ]
    else:
        daily_buckets = []

    # Last 12 months monthly buckets (subquery to avoid PG GroupingError)
    start_12m = end - timedelta(days=365)
    monthly_inner = (
        select(
            func.date_trunc("month", Order.completed_at).label("period_ts"),
            OrderItem.order_id.label("oid"),
            OrderItem.line_total.label("line_total"),
            ((OrderItem.unit_price - OrderItem.unit_cost) * OrderItem.quantity).label("item_profit"),
        )
        .select_from(OrderItem)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Order.status_relation)
        .where(
            OrderStatus.code == "COMPLETED",
            Order.completed_at >= start_12m,
            Order.completed_at <= end,
        )
    ).subquery()
    monthly_stmt = (
        select(
            monthly_inner.c.period_ts,
            func.count(func.distinct(monthly_inner.c.oid)).label("order_count"),
            func.coalesce(func.sum(monthly_inner.c.line_total), 0).label("revenue"),
            func.coalesce(func.sum(monthly_inner.c.item_profit), 0).label("profit"),
        )
        .select_from(monthly_inner)
        .group_by(monthly_inner.c.period_ts)
        .order_by(monthly_inner.c.period_ts)
    )
    monthly_result = await db.execute(monthly_stmt)
    time_series_monthly = []
    for r in monthly_result.all():
        pdate = _to_period_date(r.period_ts)
        if pdate is None:
            continue
        time_series_monthly.append({
            "period": pdate.isoformat(),
            "period_end": _period_end(pdate, "monthly"),
            "order_count": int(r.order_count),
            "revenue": round(float(r.revenue), 2),
            "profit": round(float(r.profit), 2),
        })

    # Orders by status in range (pipeline)
    status_stmt = (
        select(OrderStatus.code, func.count(Order.id).label("cnt"))
        .select_from(Order)
        .join(Order.status_relation)
        .where(Order.created_at >= start, Order.created_at <= end)
        .group_by(OrderStatus.id, OrderStatus.code)
    )
    status_result = await db.execute(status_stmt)
    orders_by_status = [
        {"status": r.code, "count": int(r.cnt)}
        for r in status_result.all()
    ]

    # Low-stock snapshot (current state, top 10)
    low_stock_result = await db.execute(
        select(InventoryItem)
        .options(joinedload(InventoryItem.variant).joinedload(Variant.product))
        .where(InventoryItem.stocks <= InventoryItem.low_stock_threshold)
        .order_by(InventoryItem.stocks.asc())
        .limit(10)
    )
    low_stock_items = list(low_stock_result.unique().scalars().all())
    low_stock_count_all = await db.execute(
        select(func.count(InventoryItem.id)).where(
            InventoryItem.stocks <= InventoryItem.low_stock_threshold
        )
    )
    low_stock_total = int(low_stock_count_all.scalar() or 0)
    low_stock_snapshot = {
        "count": low_stock_total,
        "items": [
            {
                "variant_id": inv.variant_id,
                "product_id": inv.variant.product.id,
                "product_name": inv.variant.product.name,
                "variant_name": inv.variant.name,
                "stocks": inv.stocks,
                "low_stock_threshold": inv.low_stock_threshold,
            }
            for inv in low_stock_items
        ],
    }

    top_stmt = (
        select(
            OrderItem.product_id,
            OrderItem.name,
            func.sum(OrderItem.quantity).label("units_sold"),
            func.sum(OrderItem.line_total).label("revenue"),
        )
        .where(OrderItem.order_id.in_(select(completed_subq.c.id)))
        .group_by(OrderItem.product_id, OrderItem.name)
        .order_by(func.sum(OrderItem.line_total).desc())
        .limit(min(max(1, top_limit), 100))
    )
    top_result = await db.execute(top_stmt)
    top_products = [
        {
            "product_id": r.product_id,
            "name": r.name,
            "units_sold": int(r.units_sold),
            "revenue": float(r.revenue),
        }
        for r in top_result.all()
    ]

    # Revenue by category: OrderItem -> Product -> product_categories -> Category (M2M)
    category_stmt = (
        select(
            Category.id.label("category_id"),
            Category.name.label("category_name"),
            func.sum(OrderItem.line_total).label("revenue"),
            func.sum(OrderItem.quantity).label("units_sold"),
        )
        .select_from(OrderItem)
        .join(Product, OrderItem.product_id == Product.id)
        .join(product_categories, product_categories.c.product_id == Product.id)
        .join(Category, Category.id == product_categories.c.category_id)
        .where(OrderItem.order_id.in_(select(completed_subq.c.id)))
        .group_by(Category.id, Category.name)
        .order_by(func.sum(OrderItem.line_total).desc())
    )
    category_result = await db.execute(category_stmt)
    revenue_by_category = [
        {
            "category_id": r.category_id,
            "category_name": r.category_name,
            "revenue": float(r.revenue),
            "units_sold": int(r.units_sold),
        }
        for r in category_result.all()
    ]

    return {
        "range": range,
        "start_date": start.date().isoformat() if start else None,
        "end_date": end.date().isoformat() if end else None,
        "granularity": granularity,
        "summary": {
            "order_count": order_count,
            "total_sales": total_sales,
            "total_profit": round(total_profit, 2),
            "profit_margin_pct": profit_margin_pct,
            "average_order_value": round(average_order_value, 2),
        },
        "previous_period": previous_period,
        "daily": daily_buckets,
        "time_series": time_series,
        "time_series_monthly": time_series_monthly,
        "top_products": top_products,
        "revenue_by_category": revenue_by_category,
        "orders_by_status": orders_by_status,
        "low_stock_snapshot": low_stock_snapshot,
    }
