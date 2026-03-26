"""Employee service: list, get, create, update, delete (with audit)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record as record_audit
from app.crud import employee as employee_crud
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.employee import EmployeeCreate, EmployeeOut, EmployeeUpdate


class EmployeeService:
    """Orchestrates employee operations; records audit for mutations."""

    @staticmethod
    async def list_employees(
        db: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        q: str | None = None,
    ) -> PaginatedResponse[EmployeeOut]:
        page_size = min(page_size, 100)
        skip = (page - 1) * page_size
        items, total = await employee_crud.list_employees(
            db, skip=skip, limit=page_size, q=q
        )
        total_pages = (total + page_size - 1) // page_size if page_size else 0
        return PaginatedResponse[EmployeeOut](
            results=[EmployeeOut.model_validate(e) for e in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    async def get_employee(db: AsyncSession, employee_id: int) -> EmployeeOut | None:
        e = await employee_crud.get_employee(db, employee_id)
        return EmployeeOut.model_validate(e) if e else None

    @staticmethod
    async def create_employee(
        db: AsyncSession,
        payload: EmployeeCreate,
        *,
        current_user: User,
        request_id: str | None = None,
    ) -> EmployeeOut:
        created = await employee_crud.create_employee(
            db,
            name=payload.name,
            email=payload.email,
            position=payload.position,
            address=payload.address,
            contact=payload.contact,
        )
        await record_audit(db, current_user, "create", "employee", resource_id=created.id, details=created.email, request_id=request_id)
        return EmployeeOut.model_validate(created)

    @staticmethod
    async def update_employee(
        db: AsyncSession,
        employee_id: int,
        payload: EmployeeUpdate,
        *,
        current_user: User,
        request_id: str | None = None,
    ) -> EmployeeOut | None:
        e = await employee_crud.get_employee(db, employee_id)
        if not e:
            return None
        updated = await employee_crud.update_employee(db, e, **payload.model_dump(exclude_unset=True))
        details = ", ".join(payload.model_dump(exclude_unset=True).keys()) or "employee"
        await record_audit(db, current_user, "update", "employee", resource_id=employee_id, details=details, request_id=request_id)
        return EmployeeOut.model_validate(updated)

    @staticmethod
    async def delete_employee(
        db: AsyncSession,
        employee_id: int,
        *,
        current_user: User,
        request_id: str | None = None,
    ) -> bool:
        e = await employee_crud.get_employee(db, employee_id)
        if not e:
            return False
        email = e.email
        await employee_crud.delete_employee(db, e)
        await record_audit(db, current_user, "delete", "employee", resource_id=employee_id, details=email, request_id=request_id)
        return True
