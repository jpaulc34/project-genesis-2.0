from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_current_user, require_permission
from app.core.idempotency import (
    get_idempotency_key,
    get_cached_response,
    set_cached_response,
    idempotent_json_response,
)
from app.models.user import User
from app.schemas.common import ApiError
from app.schemas.order import OrderCreate, OrderOut, OrderItemIn, ReturnItemIn
from app.services.order import OrderService

IDEMPOTENCY_HEADER_DESC = (
    "Optional. Client-generated key for idempotent payment. "
    "Duplicate requests with the same key return the cached response (24h)."
)

router = APIRouter(prefix="/pos", dependencies=[Depends(require_permission("pos", write=True))])


def _handle_order_result(out: OrderOut | None):
    if out is None:
        raise HTTPException(404, "Not found")
    return out


@router.post("/orders", response_model=OrderOut)
async def pos_create_order(
    payload: OrderCreate,
    db: AsyncSession = Depends(get_db),
    check_stock: bool = False,
):
    try:
        return await OrderService.create_order(db, payload, check_stock=check_stock)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/orders/{order_id}/items", response_model=OrderOut)
async def pos_add_item(
    order_id: int,
    payload: OrderItemIn,
    db: AsyncSession = Depends(get_db),
    check_stock: bool = False,
):
    try:
        out = await OrderService.add_item(db, order_id, payload, check_stock=check_stock)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return _handle_order_result(out)


@router.put("/orders/{order_id}/items/{item_id}", response_model=OrderOut)
async def pos_update_item(
    order_id: int,
    item_id: int,
    quantity: int | None = None,
    unit_price: float | None = None,
    db: AsyncSession = Depends(get_db),
):
    try:
        out = await OrderService.update_item(db, order_id, item_id, quantity=quantity, unit_price=unit_price)
    except ValueError:
        raise HTTPException(404, "Item not found")
    return _handle_order_result(out)


@router.delete("/orders/{order_id}/items/{item_id}", response_model=OrderOut)
async def pos_delete_item(order_id: int, item_id: int, db: AsyncSession = Depends(get_db)):
    try:
        out = await OrderService.delete_item(db, order_id, item_id)
    except ValueError:
        raise HTTPException(404, "Item not found")
    return _handle_order_result(out)


@router.post("/orders/{order_id}/items/{item_id}/return", response_model=OrderOut)
async def pos_return_item(
    order_id: int,
    item_id: int,
    payload: ReturnItemIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return part or all of a line. Only for COMPLETED orders. Restores stock and recalculates totals."""
    try:
        out = await OrderService.return_item(
            db, order_id, item_id, payload, user_id=current_user.id
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    return _handle_order_result(out)


@router.post("/orders/{order_id}/refund", response_model=OrderOut)
async def pos_refund_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Full refund: restore stock and set order status to REFUNDED. Only for COMPLETED orders."""
    try:
        out = await OrderService.refund_order(db, order_id, user_id=current_user.id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return _handle_order_result(out)


@router.post("/orders/{order_id}/checkout", response_model=OrderOut)
async def pos_checkout(order_id: int, db: AsyncSession = Depends(get_db)):
    out = await OrderService.get_order(db, order_id)
    return _handle_order_result(out)


@router.post(
    "/orders/{order_id}/payment",
    responses={401: {"model": ApiError}, 403: {"model": ApiError}, 404: {"model": ApiError}, 409: {"model": ApiError}},
)
async def pos_payment(
    order_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key", description=IDEMPOTENCY_HEADER_DESC),
):
    idem_key = idempotency_key or get_idempotency_key(request)
    if idem_key:
        cached = await get_cached_response(idem_key)
        if cached:
            return idempotent_json_response(cached)

    try:
        out = await OrderService.complete_order(db, order_id, user_id=current_user.id)
    except ValueError as e:
        raise HTTPException(409, str(e))
    if out is None:
        raise HTTPException(404, "Not found")
    body = {"ok": True, "order_id": out.id}
    if idem_key:
        await set_cached_response(idem_key, 200, body)
    return body


@router.get("/orders/{order_id}/receipt")
async def pos_receipt(order_id: int, db: AsyncSession = Depends(get_db)):
    out = await OrderService.get_order(db, order_id)
    if out is None:
        raise HTTPException(404, "Not found")

    def net_qty(i):
        return i.quantity - getattr(i, "quantity_returned", 0)

    def net_amount(i):
        return net_qty(i) * i.unit_price

    receipt = {
        "order_no": out.order_no,
        "items": [
            {"name": i.name, "variant": i.variant_label or "", "qty": net_qty(i), "amount": net_amount(i)}
            for i in out.items
            if net_qty(i) > 0
        ],
        "subtotal": out.subtotal,
        "tax": out.tax_amount,
        "total": out.total,
    }
    if out.discount_amount and out.discount_percent is not None:
        receipt["discount_percent"] = out.discount_percent
        receipt["discount_amount"] = out.discount_amount
    return receipt


class SetOrderCustomerIn(BaseModel):
    customer_id: int | None = None


@router.put("/orders/{order_id}/customer", response_model=OrderOut)
async def pos_set_order_customer(
    order_id: int,
    payload: SetOrderCustomerIn,
    db: AsyncSession = Depends(get_db),
):
    """Attach or clear customer on order (e.g. mechanic for discount). Recalculates totals."""
    out = await OrderService.set_order_customer(db, order_id, payload.customer_id)
    return _handle_order_result(out)
