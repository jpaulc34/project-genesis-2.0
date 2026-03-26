from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.core.audit import record as record_audit
from app.core.idempotency import (
    get_idempotency_key,
    get_cached_response,
    set_cached_response,
    idempotent_json_response,
)
from app.models.user import User
from app.schemas.common import ApiError
from app.schemas.common import PaginatedResponse
from app.schemas.report import OrderStatsReport
from app.schemas.order import OrderCreate, OrderOut, OrderStatusUpdate
from app.services.order import OrderService
from app.services import ReportService

IDEMPOTENCY_HEADER_DESC = (
    "Optional. Client-generated key for idempotent create. "
    "Duplicate requests with the same key return the cached response (24h)."
)

router = APIRouter(prefix="/orders")


OrderStatsGroupBy = Literal["day", "month", "year", "quarter"]
ORDER_STATUS_CODES = {"ACTIVE", "COMPLETED", "CANCELLED", "REFUNDED"}


@router.get(
    "",
    response_model=PaginatedResponse[OrderOut],
    dependencies=[Depends(require_permission("order", write=False))],
)
async def list_orders(
    db: AsyncSession = Depends(get_db),
    q: str | None = None,
    status: str | None = None,
    customer_id: int | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = 1,
    page_size: int = 20,
):
    """List orders with optional search (order_no), filters (status, customer_id, date range), and pagination (max page_size 100)."""
    return await OrderService.list_orders(
        db,
        q=q,
        status=status,
        customer_id=customer_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/stats",
    response_model=OrderStatsReport,
    dependencies=[Depends(require_permission("order", write=False))],
)
async def order_stats(
    db: AsyncSession = Depends(get_db),
    from_date: date | None = Query(None, alias="from", description="Start date (YYYY-MM-DD)"),
    to: date | None = Query(None, alias="to", description="End date (YYYY-MM-DD)"),
    status: list[str] | None = Query(
        None,
        description="Filter by status. Default: 'all' (all statuses, with by_status breakdown). "
        "Or one or more: ACTIVE, COMPLETED, CANCELLED, REFUNDED. "
        "Supports ?status=all (default) or ?status=ACTIVE&status=COMPLETED or ?status=ACTIVE,COMPLETED.",
    ),
    group_by: OrderStatsGroupBy = Query(
        "day",
        description="Time bucket for aggregation: day, month, year, or quarter.",
    ),
):
    # Default: no status param or status=all → include all statuses (statuses=None)
    raw_statuses: list[str] = []
    if status:
        for item in status:
            parts = [p.strip().upper() for p in item.split(",") if p.strip()]
            raw_statuses.extend(parts)
    # Normalize "all" to no filter
    if not raw_statuses or (len(raw_statuses) == 1 and raw_statuses[0] == "ALL"):
        statuses = None
    else:
        statuses = raw_statuses
        invalid = [s for s in statuses if s not in ORDER_STATUS_CODES]
        if invalid:
            raise HTTPException(status_code=422, detail=f"Invalid status values: {', '.join(sorted(set(invalid)))}")

    data = await ReportService.orders_stats(
        db,
        statuses=statuses,
        group_by=group_by,
        start_date=from_date,
        end_date=to,
    )
    return data


@router.get("/{order_id}", response_model=OrderOut, dependencies=[Depends(require_permission("order", write=False))])
async def get_order(order_id: int, db: AsyncSession = Depends(get_db)):
    out = await OrderService.get_order(db, order_id)
    if not out:
        raise HTTPException(404, "Not found")
    return out


@router.post(
    "",
    response_model=OrderOut,
    responses={401: {"model": ApiError}, 403: {"model": ApiError}, 422: {"model": ApiError}},
)
async def create_order(
    payload: OrderCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("order", write=True)),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key", description=IDEMPOTENCY_HEADER_DESC),
):
    idem_key = idempotency_key or get_idempotency_key(request)
    if idem_key:
        cached = await get_cached_response(idem_key)
        if cached:
            return idempotent_json_response(cached)

    try:
        out = await OrderService.create_order(db, payload)
    except ValueError as e:
        raise HTTPException(409, str(e))
    request_id = getattr(request.state, "request_id", None)
    await record_audit(db, current_user, "create", "order", resource_id=out.id, details=f"status={out.status}", request_id=request_id)
    if idem_key:
        await set_cached_response(idem_key, 200, out.model_dump(mode="json"))
    return out


@router.put("/{order_id}/status", response_model=OrderOut)
async def update_status(
    order_id: int,
    payload: OrderStatusUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("order", write=True)),
):
    try:
        out = await OrderService.update_status(db, order_id, payload.status, user_id=current_user.id)
    except ValueError as e:
        raise HTTPException(409, str(e))
    if out is None:
        raise HTTPException(404, "Not found")
    request_id = getattr(request.state, "request_id", None)
    await record_audit(db, current_user, "update", "order", resource_id=order_id, details=f"status={payload.status}", request_id=request_id)
    return out
