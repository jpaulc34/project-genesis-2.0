from datetime import datetime, timezone
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.order import Order
from app.models.order_status import OrderStatus
from app.models.order_item import OrderItem
from app.models.product import Product, Variant
from app.models.customer import Customer, DiscountRule
from app.crud import inventory as inventory_crud


async def list_order_statuses(
    db: AsyncSession, skip: int = 0, limit: int = 100
) -> tuple[list[OrderStatus], int]:
    count_result = await db.execute(select(func.count()).select_from(OrderStatus))
    total = count_result.scalar() or 0
    result = await db.execute(
        select(OrderStatus)
        .order_by(OrderStatus.sort_order, OrderStatus.id)
        .offset(skip)
        .limit(limit)
    )
    return list(result.scalars().all()), total


async def _get_status_by_code(db: AsyncSession, code: str) -> OrderStatus:
    result = await db.execute(select(OrderStatus).where(OrderStatus.code == code))
    s = result.scalar_one_or_none()
    if not s:
        raise ValueError(f"Unknown order status: {code}")
    return s


async def _unit_cost(db: AsyncSession, product_id: int, variant_id: int | None) -> float:
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        return 0.0
    if variant_id:
        result = await db.execute(
            select(Variant).where(Variant.id == variant_id, Variant.product_id == product_id)
        )
        variant = result.scalar_one_or_none()
        if variant and variant.cost is not None:
            return float(variant.cost)
    return float(product.cost)


async def _unit_costs_batch(db: AsyncSession, items: list) -> dict[tuple[int, int | None], float]:
    """Batch-load Product/Variant costs for items. Returns (product_id, variant_id) -> cost."""
    product_ids = list({getattr(i, "product_id") for i in items if getattr(i, "product_id", None)})
    if not product_ids:
        return {}
    result = await db.execute(select(Product).where(Product.id.in_(product_ids)))
    products = {p.id: float(p.cost or 0) for p in result.scalars().all()}
    variant_pairs = [
        (getattr(i, "product_id"), getattr(i, "variant_id"))
        for i in items
        if getattr(i, "variant_id", None) is not None
    ]
    variant_ids = list({v for _, v in variant_pairs if v is not None})
    cost_lookup: dict[tuple[int, int | None], float] = {}
    for pid in product_ids:
        cost_lookup[(pid, None)] = products.get(pid, 0.0)
    if not variant_ids:
        return cost_lookup
    result = await db.execute(
        select(Variant.id, Variant.product_id, Variant.cost).where(Variant.id.in_(variant_ids))
    )
    for row in result.all():
        vid, pid, cost = row[0], row[1], row[2]
        cost_lookup[(pid, vid)] = float(cost) if cost is not None else products.get(pid, 0.0)
    return cost_lookup


def _recalc(order: Order) -> None:
    """Subtotal/total use net quantity (quantity - quantity_returned) per line.
    When discount_percent is set (e.g. mechanic), discount is applied; tax on (subtotal - discount).
    """
    net_subtotal = sum(
        (i.quantity - getattr(i, "quantity_returned", 0)) * i.unit_price
        for i in order.items
    )
    order.subtotal = float(net_subtotal)
    discount_pct = getattr(order, "discount_percent", None)
    if discount_pct is not None and discount_pct > 0:
        order.discount_amount = round(order.subtotal * (discount_pct / 100.0), 2)
    else:
        order.discount_amount = 0.0
    taxable = order.subtotal - order.discount_amount
    order.tax_amount = round(float(taxable * order.tax_rate), 2)
    order.total = round(float(taxable + order.tax_amount), 2)


def _orders_where(
    stmt,
    *,
    q: str | None = None,
    status: str | None = None,
    customer_id: int | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
):
    if q:
        stmt = stmt.where(Order.order_no.ilike(f"%{q}%"))
    if status:
        stmt = stmt.join(Order.status_relation).where(OrderStatus.code == status)
    if customer_id is not None:
        stmt = stmt.where(Order.customer_id == customer_id)
    if date_from:
        stmt = stmt.where(Order.created_at >= date_from)
    if date_to:
        stmt = stmt.where(Order.created_at <= date_to)
    return stmt


async def list_orders(
    db: AsyncSession,
    *,
    q: str | None = None,
    status: str | None = None,
    customer_id: int | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[Order], int]:
    count_stmt = select(func.count()).select_from(Order)
    count_stmt = _orders_where(
        count_stmt, q=q, status=status, customer_id=customer_id, date_from=date_from, date_to=date_to
    )
    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0

    data_stmt = (
        select(Order)
        .options(
            joinedload(Order.status_relation),
            joinedload(Order.customer),
            joinedload(Order.items).joinedload(OrderItem.variant).joinedload(Variant.inventory),
        )
    )
    data_stmt = _orders_where(
        data_stmt, q=q, status=status, customer_id=customer_id, date_from=date_from, date_to=date_to
    )
    data_stmt = data_stmt.order_by(Order.id.desc()).offset(skip).limit(limit)
    result = await db.execute(data_stmt)
    return list(result.unique().scalars().all()), total


async def get_order(db: AsyncSession, order_id: int) -> Order | None:
    result = await db.execute(
        select(Order)
        .options(
            joinedload(Order.items).joinedload(OrderItem.variant).joinedload(Variant.inventory),
            joinedload(Order.status_relation),
            joinedload(Order.customer),
        )
        .where(Order.id == order_id)
    )
    return result.unique().scalar_one_or_none()


async def _discount_percent_for_customer(db: AsyncSession, customer: Customer) -> float | None:
    """Resolve discount percent for a customer. Mechanics use customer override or default rule."""
    if customer.customer_type != "mechanic":
        return None
    if customer.discount_percent is not None:
        return float(customer.discount_percent)
    result = await db.execute(
        select(DiscountRule.discount_percent).where(DiscountRule.customer_type == "mechanic")
    )
    row = result.one_or_none()
    return float(row[0]) if row else None


async def _check_order_stock(db: AsyncSession, items: list) -> None:
    """Raise ValueError if any item (with variant_id) has quantity exceeding available stock."""
    variant_ids = [
        getattr(item, "variant_id")
        for item in items
        if getattr(item, "variant_id", None) is not None and (getattr(item, "quantity", 0) or 0) > 0
    ]
    if not variant_ids:
        return
    stock_map = await inventory_crud.get_available_stock_batch(db, variant_ids)
    for item in items:
        vid = getattr(item, "variant_id", None)
        if vid is None:
            continue
        qty = getattr(item, "quantity", 0) or 0
        if qty <= 0:
            continue
        available = stock_map.get(vid, 0)
        if available < qty:
            name = getattr(item, "name", "Item")
            raise ValueError(
                f"Insufficient stock for {name} (variant_id={vid}): requested {qty}, available {available}"
            )


async def create_order(db: AsyncSession, payload, *, check_stock: bool = False) -> Order:
    if check_stock and getattr(payload, "items", None):
        await _check_order_stock(db, payload.items)
    active = await _get_status_by_code(db, "ACTIVE")
    customer_id = getattr(payload, "customer_id", None)
    discount_percent = None
    if customer_id:
        result = await db.execute(select(Customer).where(Customer.id == customer_id))
        customer = result.scalar_one_or_none()
        if customer:
            discount_percent = await _discount_percent_for_customer(db, customer)
    order = Order(
        order_no=payload.order_no,
        status_id=active.id,
        customer_id=customer_id,
        discount_percent=discount_percent,
    )
    db.add(order)
    await db.flush()
    cost_lookup = await _unit_costs_batch(db, payload.items)
    for item in payload.items:
        key = (item.product_id, item.variant_id)
        unit_cost = cost_lookup.get(key, cost_lookup.get((item.product_id, None), 0.0))
        oi = OrderItem(
            order_id=order.id,
            product_id=item.product_id,
            variant_id=item.variant_id,
            name=item.name,
            variant_label=item.variant_label,
            quantity=item.quantity,
            unit_price=item.unit_price,
            unit_cost=unit_cost,
            line_total=item.quantity * item.unit_price,
        )
        db.add(oi)
    await db.flush()
    await db.refresh(order, ["items"])
    await db.run_sync(lambda _: _recalc(order))
    await db.commit()
    await db.refresh(order)
    return order


async def set_status(
    db: AsyncSession, order: Order, status: str, *, user_id: int | None = None
) -> Order:
    if status == "COMPLETED":
        await db.refresh(order, ["items"])
        variant_ids = [
            item.variant_id
            for item in order.items
            if item.variant_id is not None
            and (item.quantity - getattr(item, "quantity_returned", 0)) > 0
        ]
        stock_map = await inventory_crud.get_available_stock_batch(db, variant_ids) if variant_ids else {}
        for item in order.items:
            vid = item.variant_id
            if vid is None:
                continue
            net_qty = item.quantity - getattr(item, "quantity_returned", 0)
            if net_qty <= 0:
                continue
            available = stock_map.get(vid, 0)
            if available < net_qty:
                raise ValueError(
                    f"Insufficient stock for {item.name} (variant_id={vid}): "
                    f"need {net_qty}, available {available}"
                )
        for item in order.items:
            vid = item.variant_id
            if vid is None:
                continue
            net_qty = item.quantity - getattr(item, "quantity_returned", 0)
            if net_qty <= 0:
                continue
            await inventory_crud.adjust_stocks(
                db,
                vid,
                -net_qty,
                commit=False,
                movement_type="sale",
                reference_type="order",
                reference_id=order.id,
                notes=f"Order {order.order_no}",
                created_by_id=user_id,
            )
    status_row = await _get_status_by_code(db, status)
    order.status_id = status_row.id
    if status == "COMPLETED":
        order.completed_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(order)
    return order


async def return_item(
    db: AsyncSession,
    order: Order,
    item_id: int,
    quantity: int = 1,
    *,
    user_id: int | None = None,
) -> Order:
    """Record return of quantity for a line. Only for COMPLETED orders. Restores stock and recalculates totals."""
    if order.status != "COMPLETED":
        raise ValueError("Returns only allowed for COMPLETED orders")
    await db.refresh(order, ["items"])
    item = next((i for i in order.items if i.id == item_id), None)
    if not item:
        raise ValueError("item not found")
    qty_returned = getattr(item, "quantity_returned", 0)
    max_return = item.quantity - qty_returned
    if quantity <= 0 or quantity > max_return:
        raise ValueError(f"quantity must be between 1 and {max_return}")
    if item.variant_id is not None:
        await inventory_crud.adjust_stocks(
            db,
            item.variant_id,
            quantity,
            commit=False,
            movement_type="return",
            reference_type="order_item",
            reference_id=item.id,
            notes=f"Return from order {order.order_no}",
            created_by_id=user_id,
        )
    item.quantity_returned = qty_returned + quantity
    await db.refresh(order, ["items"])
    await db.run_sync(lambda _: _recalc(order))
    await db.commit()
    await db.refresh(order)
    return order


async def refund_order(
    db: AsyncSession, order: Order, *, user_id: int | None = None
) -> Order:
    """Full refund: restore stock for all lines, set status to REFUNDED. Only for COMPLETED orders."""
    if order.status != "COMPLETED":
        raise ValueError("Refund only allowed for COMPLETED orders")
    await db.refresh(order, ["items"])
    for item in order.items:
        vid = item.variant_id
        if vid is None:
            continue
        restorable = item.quantity - getattr(item, "quantity_returned", 0)
        if restorable <= 0:
            continue
        await inventory_crud.adjust_stocks(
            db,
            vid,
            restorable,
            commit=False,
            movement_type="refund",
            reference_type="order",
            reference_id=order.id,
            notes=f"Refund order {order.order_no}",
            created_by_id=user_id,
        )
    refunded = await _get_status_by_code(db, "REFUNDED")
    order.status_id = refunded.id
    order.refunded_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(order)
    return order


async def add_item(
    db: AsyncSession, order: Order, payload, *, check_stock: bool = False
) -> Order:
    if check_stock and getattr(payload, "variant_id", None) is not None and getattr(payload, "quantity", 0) > 0:
        stock_map = await inventory_crud.get_available_stock_batch(db, [payload.variant_id])
        available = stock_map.get(payload.variant_id, 0)
        if available < payload.quantity:
            raise ValueError(
                f"Insufficient stock for {getattr(payload, 'name', 'Item')} "
                f"(variant_id={payload.variant_id}): requested {payload.quantity}, available {available}"
            )
    cost_lookup = await _unit_costs_batch(db, [payload])
    key = (payload.product_id, payload.variant_id)
    unit_cost = cost_lookup.get(key, cost_lookup.get((payload.product_id, None), 0.0))
    oi = OrderItem(
        order_id=order.id,
        product_id=payload.product_id,
        variant_id=payload.variant_id,
        name=payload.name,
        variant_label=payload.variant_label,
        quantity=payload.quantity,
        unit_price=payload.unit_price,
        unit_cost=unit_cost,
        line_total=payload.quantity * payload.unit_price,
    )
    db.add(oi)
    await db.flush()
    await db.refresh(order, ["items"])
    await db.run_sync(lambda _: _recalc(order))
    await db.commit()
    await db.refresh(order)
    return order


async def update_item(
    db: AsyncSession, order: Order, item_id: int,
    quantity: int | None = None, unit_price: float | None = None,
) -> Order:
    item = next((i for i in order.items if i.id == item_id), None)
    if not item:
        raise ValueError("item not found")
    if quantity is not None:
        item.quantity = quantity
    if unit_price is not None:
        item.unit_price = unit_price
    item.line_total = item.quantity * item.unit_price
    await db.refresh(order, ["items"])
    await db.run_sync(lambda _: _recalc(order))
    await db.commit()
    await db.refresh(order)
    return order


async def delete_item(db: AsyncSession, order: Order, item_id: int) -> Order:
    item = next((i for i in order.items if i.id == item_id), None)
    if not item:
        raise ValueError("item not found")
    await db.delete(item)
    await db.flush()
    await db.refresh(order, ["items"])
    await db.run_sync(lambda _: _recalc(order))
    await db.commit()
    await db.refresh(order)
    return order


async def set_order_customer(db: AsyncSession, order: Order, customer_id: int | None) -> Order:
    """Attach or clear customer on order; recalc discount (e.g. mechanic discount)."""
    order.customer_id = customer_id
    if not customer_id:
        order.discount_percent = None
        order.discount_amount = 0.0
    else:
        result = await db.execute(select(Customer).where(Customer.id == customer_id))
        customer = result.scalar_one_or_none()
        if customer:
            order.discount_percent = await _discount_percent_for_customer(db, customer)
        else:
            order.discount_percent = None
    await db.refresh(order, ["items"])
    await db.run_sync(lambda _: _recalc(order))
    await db.commit()
    await db.refresh(order)
    return order
