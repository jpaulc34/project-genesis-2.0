"""Customer service: list, get, create, update customers."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.crud import customer as customer_crud
from app.schemas.common import PaginatedResponse
from app.schemas.customer import CustomerCreate, CustomerOut, CustomerUpdate


class CustomerService:
    """Orchestrates customer operations."""

    @staticmethod
    async def list_customers(
        db: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        q: str | None = None,
    ) -> PaginatedResponse[CustomerOut]:
        page_size = min(page_size, 100)
        skip = (page - 1) * page_size
        items, total = await customer_crud.list_customers(
            db, skip=skip, limit=page_size, q=q
        )
        total_pages = (total + page_size - 1) // page_size if page_size else 0
        return PaginatedResponse[CustomerOut](
            results=[CustomerOut.model_validate(c) for c in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    async def get_customer(db: AsyncSession, customer_id: int) -> CustomerOut | None:
        c = await customer_crud.get_customer(db, customer_id)
        return CustomerOut.model_validate(c) if c else None

    @staticmethod
    async def create_customer(db: AsyncSession, payload: CustomerCreate) -> CustomerOut:
        created = await customer_crud.create_customer(db, payload)
        return CustomerOut.model_validate(created)

    @staticmethod
    async def update_customer(
        db: AsyncSession,
        customer_id: int,
        payload: CustomerUpdate,
    ) -> CustomerOut | None:
        c = await customer_crud.get_customer(db, customer_id)
        if not c:
            return None
        updated = await customer_crud.update_customer(db, c, payload)
        return CustomerOut.model_validate(updated)
