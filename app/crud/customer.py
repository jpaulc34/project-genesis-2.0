from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.customer import Customer


async def list_customers(
    db: AsyncSession, skip: int = 0, limit: int = 20, q: str | None = None
) -> tuple[list[Customer], int]:
    base = select(Customer)
    if q:
        like = f"%{q}%"
        base = base.where(
            (Customer.name.ilike(like)) | (Customer.customer_type.ilike(like))
        )
    count_result = await db.execute(select(func.count()).select_from(base.subquery()))
    total = count_result.scalar() or 0
    result = await db.execute(
        base.order_by(Customer.name).offset(skip).limit(limit)
    )
    return list(result.scalars().all()), total


async def get_customer(db: AsyncSession, customer_id: int) -> Customer | None:
    result = await db.execute(select(Customer).where(Customer.id == customer_id))
    return result.scalar_one_or_none()


async def create_customer(db: AsyncSession, payload) -> Customer:
    c = Customer(
        name=payload.name,
        customer_type=payload.customer_type,
        discount_percent=payload.discount_percent,
    )
    db.add(c)
    await db.commit()
    await db.refresh(c)
    return c


async def update_customer(db: AsyncSession, customer: Customer, payload) -> Customer:
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(customer, k, v)
    await db.commit()
    await db.refresh(customer)
    return customer
