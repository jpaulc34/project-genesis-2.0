from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.schemas.common import PaginatedResponse
from app.schemas.customer import CustomerCreate, CustomerOut, CustomerUpdate
from app.services import CustomerService

router = APIRouter(
    prefix="/customers",
    dependencies=[Depends(require_permission("pos", write=False))],
)


@router.get("", response_model=PaginatedResponse[CustomerOut])
async def list_customers(
    page: int = 1,
    page_size: int = 20,
    q: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """List customers. Optional search (name, customer_type). Pagination via page and page_size (max 100)."""
    return await CustomerService.list_customers(db, page=page, page_size=page_size, q=q)


@router.get("/{customer_id}", response_model=CustomerOut)
async def get_customer(customer_id: int, db: AsyncSession = Depends(get_db)):
    c = await CustomerService.get_customer(db, customer_id)
    if not c:
        raise HTTPException(404, "Not found")
    return c


@router.post("", response_model=CustomerOut)
async def create_customer(
    payload: CustomerCreate,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("pos", write=True)),
):
    return await CustomerService.create_customer(db, payload)


@router.put("/{customer_id}", response_model=CustomerOut)
async def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("pos", write=True)),
):
    c = await CustomerService.update_customer(db, customer_id, payload)
    if not c:
        raise HTTPException(404, "Not found")
    return c
