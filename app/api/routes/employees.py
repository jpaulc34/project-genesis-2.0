from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.employee import EmployeeCreate, EmployeeOut, EmployeeUpdate
from app.services import EmployeeService

router = APIRouter(prefix="/employees")


@router.get(
    "",
    response_model=PaginatedResponse[EmployeeOut],
    dependencies=[Depends(require_permission("employees", write=False))],
)
async def list_employees(
    page: int = 1,
    page_size: int = 20,
    q: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """List employees. Optional search (name, email, position). Pagination via page and page_size (max 100)."""
    return await EmployeeService.list_employees(db, page=page, page_size=page_size, q=q)


@router.post("", response_model=EmployeeOut)
async def create_employee(
    payload: EmployeeCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("employees", write=True)),
):
    return await EmployeeService.create_employee(
        db,
        payload,
        current_user=current_user,
        request_id=getattr(request.state, "request_id", None),
    )


@router.put("/{employee_id}", response_model=EmployeeOut)
async def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("employees", write=True)),
):
    e = await EmployeeService.update_employee(
        db,
        employee_id,
        payload,
        current_user=current_user,
        request_id=getattr(request.state, "request_id", None),
    )
    if not e:
        raise HTTPException(404, "Not found")
    return e


@router.delete("/{employee_id}")
async def delete_employee(
    employee_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("employees", write=True)),
):
    ok = await EmployeeService.delete_employee(
        db,
        employee_id,
        current_user=current_user,
        request_id=getattr(request.state, "request_id", None),
    )
    if not ok:
        raise HTTPException(404, "Not found")
    return {"ok": True}
