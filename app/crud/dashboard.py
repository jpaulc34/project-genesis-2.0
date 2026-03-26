from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.inventory import InventoryItem
from app.models.product import Product, Variant


async def summary(db: AsyncSession) -> dict:
    result = await db.execute(select(func.count(Order.id)))
    total_orders = result.scalar() or 0
    result = await db.execute(select(func.coalesce(func.sum(Order.total), 0.0)))
    total_sales = result.scalar() or 0.0
    profit = total_sales  # placeholder
    result = await db.execute(select(func.coalesce(func.sum(OrderItem.quantity), 0)))
    products_sold = result.scalar() or 0
    result = await db.execute(select(func.coalesce(func.max(OrderItem.quantity), 0)))
    top_selling = result.scalar() or 0
    result = await db.execute(select(func.count(Product.id)))
    total_products = result.scalar() or 0
    result = await db.execute(
        select(func.count(InventoryItem.id)).where(
            InventoryItem.stocks <= InventoryItem.low_stock_threshold
        )
    )
    low_stock_count = result.scalar() or 0
    return {
        "total_sales": float(total_sales),
        "total_orders": int(total_orders),
        "profit": float(profit),
        "products_sold": int(products_sold),
        "top_selling_product_sold": int(top_selling),
        "total_products": int(total_products),
        "low_stock_count": int(low_stock_count),
    }


async def low_stock(db: AsyncSession) -> list:
    result = await db.execute(
        select(InventoryItem)
        .options(joinedload(InventoryItem.variant).joinedload(Variant.product))
        .where(InventoryItem.stocks <= InventoryItem.low_stock_threshold)
        .order_by(InventoryItem.stocks.asc())
    )
    return list(result.unique().scalars().all())
