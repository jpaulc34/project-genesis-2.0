from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.role import PermissionOut, RoleCreate, RoleOut, RoleUpdate
from app.services import RoleService

router = APIRouter(prefix="/roles")


@router.get("/permissions", response_model=list[PermissionOut])
async def list_permissions(db: AsyncSession = Depends(get_db), _=Depends(require_permission("users", write=False))):
    return await RoleService.list_permissions(db)


@router.get("", response_model=PaginatedResponse[RoleOut])
async def list_roles(
    page: int = 1,
    page_size: int = 20,
    q: str | None = None,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("users", write=False)),
):
    """List roles. Optional search (name). Pagination via page and page_size (max 100)."""
    return await RoleService.list_roles(db, page=page, page_size=page_size, q=q)


@router.get("/{role_id}", response_model=RoleOut)
async def get_role(role_id: int, db: AsyncSession = Depends(get_db), _=Depends(require_permission("users", write=False))):
    role = await RoleService.get_role(db, role_id)
    if not role:
        raise HTTPException(404, "Not found")
    return role


@router.post("", response_model=RoleOut, status_code=201)
async def create_role(
    payload: RoleCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("users", write=True)),
):
    try:
        return await RoleService.create_role(
            db,
            payload,
            current_user=current_user,
            request_id=getattr(request.state, "request_id", None),
        )
    except ValueError as e:
        raise HTTPException(409, str(e))


@router.put("/{role_id}", response_model=RoleOut)
async def update_role(
    role_id: int,
    payload: RoleUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("users", write=True)),
):
    try:
        role = await RoleService.update_role(
            db,
            role_id,
            payload,
            current_user=current_user,
            request_id=getattr(request.state, "request_id", None),
        )
    except ValueError as e:
        raise HTTPException(409, str(e))
    if not role:
        raise HTTPException(404, "Not found")
    return role


@router.delete("/{role_id}", status_code=204)
async def delete_role(
    role_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("users", write=True)),
):
    try:
        await RoleService.delete_role(
            db,
            role_id,
            current_user=current_user,
            request_id=getattr(request.state, "request_id", None),
        )
    except ValueError as e:
        raise HTTPException(404, str(e)) if "Not found" in str(e) else HTTPException(409, str(e))
