"""CRUD for employees."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.employee import Employee


async def list_employees(
    db: AsyncSession, skip: int = 0, limit: int = 20, q: str | None = None
) -> tuple[list[Employee], int]:
    base = select(Employee)
    if q:
        like = f"%{q}%"
        base = base.where(
            (Employee.name.ilike(like))
            | (Employee.email.ilike(like))
            | (Employee.position.ilike(like))
        )
    count_result = await db.execute(select(func.count()).select_from(base.subquery()))
    total = count_result.scalar() or 0
    result = await db.execute(
        base.order_by(Employee.id.desc()).offset(skip).limit(limit)
    )
    return list(result.scalars().all()), total


async def get_employee(db: AsyncSession, employee_id: int) -> Employee | None:
    result = await db.execute(select(Employee).where(Employee.id == employee_id))
    return result.scalar_one_or_none()


async def get_by_email(db: AsyncSession, email: str) -> Employee | None:
    result = await db.execute(select(Employee).where(Employee.email == email))
    return result.scalar_one_or_none()


async def create_employee(db: AsyncSession, *, name: str, email: str, position: str, address: str | None = None, contact: str | None = None) -> Employee:
    e = Employee(name=name, email=email, position=position, address=address, contact=contact)
    db.add(e)
    await db.commit()
    await db.refresh(e)
    return e


async def update_employee(
    db: AsyncSession,
    employee: Employee,
    *,
    name: str | None = None,
    position: str | None = None,
    address: str | None = None,
    contact: str | None = None,
) -> Employee:
    if name is not None:
        employee.name = name
    if position is not None:
        employee.position = position
    if address is not None:
        employee.address = address
    if contact is not None:
        employee.contact = contact
    await db.commit()
    await db.refresh(employee)
    return employee


async def delete_employee(db: AsyncSession, employee: Employee) -> None:
    await db.delete(employee)
    await db.commit()
