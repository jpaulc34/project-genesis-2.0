"""Order service: create, update status, manage items, returns, refunds."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import invalidate_dashboard_async
from app.crud import order as order_crud
from app.models.order import Order
from app.schemas.common import PaginatedResponse
from app.schemas.order import OrderCreate, OrderOut, OrderItemOut, OrderItemIn, ReturnItemIn


def _order_to_out(o: Order) -> OrderOut:
    """Build OrderOut from Order ORM."""
    return OrderOut.model_validate({
        "id": o.id,
        "order_no": o.order_no,
        "status": (o.status_relation.code if o.status_relation else ""),
        "customer_id": o.customer_id,
        "subtotal": o.subtotal,
        "discount_percent": o.discount_percent,
        "discount_amount": o.discount_amount,
        "tax_rate": o.tax_rate,
        "tax_amount": o.tax_amount,
        "total": o.total,
        "items": [OrderItemOut.model_validate(i) for i in o.items],
        "created_at": o.created_at,
        "completed_at": o.completed_at,
        "refunded_at": o.refunded_at,
    })


class OrderService:
    """Orchestrates order operations: CRUD + cache invalidation."""

    @staticmethod
    async def list_orders(
        db: AsyncSession,
        *,
        q: str | None = None,
        status: str | None = None,
        customer_id: int | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[OrderOut]:
        page_size = min(page_size, 100)
        skip = (page - 1) * page_size
        orders, total = await order_crud.list_orders(
            db,
            q=q,
            status=status,
            customer_id=customer_id,
            date_from=date_from,
            date_to=date_to,
            skip=skip,
            limit=page_size,
        )
        total_pages = (total + page_size - 1) // page_size if page_size else 0
        return PaginatedResponse[OrderOut](
            results=[_order_to_out(o) for o in orders],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    async def get_order(db: AsyncSession, order_id: int) -> OrderOut | None:
        o = await order_crud.get_order(db, order_id)
        return _order_to_out(o) if o else None

    @staticmethod
    async def create_order(
        db: AsyncSession,
        payload: OrderCreate,
        *,
        check_stock: bool = False,
    ) -> OrderOut:
        """Create order. Raises ValueError on domain errors (e.g. insufficient stock)."""
        order = await order_crud.create_order(db, payload, check_stock=check_stock)
        await invalidate_dashboard_async()
        o = await order_crud.get_order(db, order.id)
        return _order_to_out(o)

    @staticmethod
    async def update_status(
        db: AsyncSession,
        order_id: int,
        status: str,
        *,
        user_id: int | None = None,
    ) -> OrderOut:
        """Update order status. Raises ValueError on domain errors."""
        o = await order_crud.get_order(db, order_id)
        if not o:
            return None
        await order_crud.set_status(db, o, status, user_id=user_id)
        await invalidate_dashboard_async()
        o2 = await order_crud.get_order(db, order_id)
        return _order_to_out(o2)

    @staticmethod
    async def add_item(
        db: AsyncSession,
        order_id: int,
        payload: OrderItemIn,
        *,
        check_stock: bool = False,
    ) -> OrderOut:
        o = await order_crud.get_order(db, order_id)
        if not o:
            return None
        await order_crud.add_item(db, o, payload, check_stock=check_stock)
        await invalidate_dashboard_async()
        o2 = await order_crud.get_order(db, order_id)
        return _order_to_out(o2)

    @staticmethod
    async def update_item(
        db: AsyncSession,
        order_id: int,
        item_id: int,
        *,
        quantity: int | None = None,
        unit_price: float | None = None,
    ) -> OrderOut | None:
        o = await order_crud.get_order(db, order_id)
        if not o:
            return None
        await order_crud.update_item(db, o, item_id, quantity=quantity, unit_price=unit_price)
        await invalidate_dashboard_async()
        o2 = await order_crud.get_order(db, order_id)
        return _order_to_out(o2)

    @staticmethod
    async def delete_item(db: AsyncSession, order_id: int, item_id: int) -> OrderOut | None:
        o = await order_crud.get_order(db, order_id)
        if not o:
            return None
        await order_crud.delete_item(db, o, item_id)
        await invalidate_dashboard_async()
        o2 = await order_crud.get_order(db, order_id)
        return _order_to_out(o2)

    @staticmethod
    async def return_item(
        db: AsyncSession,
        order_id: int,
        item_id: int,
        payload: ReturnItemIn,
        *,
        user_id: int | None = None,
    ) -> OrderOut | None:
        o = await order_crud.get_order(db, order_id)
        if not o:
            return None
        await order_crud.return_item(db, o, item_id, quantity=payload.quantity, user_id=user_id)
        await invalidate_dashboard_async()
        o2 = await order_crud.get_order(db, order_id)
        return _order_to_out(o2)

    @staticmethod
    async def refund_order(
        db: AsyncSession,
        order_id: int,
        *,
        user_id: int | None = None,
    ) -> OrderOut | None:
        o = await order_crud.get_order(db, order_id)
        if not o:
            return None
        await order_crud.refund_order(db, o, user_id=user_id)
        await invalidate_dashboard_async()
        o2 = await order_crud.get_order(db, order_id)
        return _order_to_out(o2)

    @staticmethod
    async def set_order_customer(
        db: AsyncSession,
        order_id: int,
        customer_id: int | None,
    ) -> OrderOut | None:
        o = await order_crud.get_order(db, order_id)
        if not o:
            return None
        await order_crud.set_order_customer(db, o, customer_id)
        await invalidate_dashboard_async()
        o2 = await order_crud.get_order(db, order_id)
        return _order_to_out(o2)

    @staticmethod
    async def complete_order(
        db: AsyncSession,
        order_id: int,
        *,
        user_id: int | None = None,
    ) -> OrderOut | None:
        """Set order status to COMPLETED (for checkout/payment)."""
        return await OrderService.update_status(db, order_id, "COMPLETED", user_id=user_id)
