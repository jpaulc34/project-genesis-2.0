from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.core.audit import record as record_audit
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.user import UserCreate, UserOut, UserUpdate
from app.services.user import UserService

router = APIRouter(prefix="/users")


@router.get(
    "",
    response_model=PaginatedResponse[UserOut],
    dependencies=[Depends(require_permission("users", write=False))],
)
async def list_users(
    q: str | None = None,
    role_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """List users with optional search (name, email) and filter by role_id. Pagination via page and page_size (max 100)."""
    return await UserService.list_users(db, q=q, role_id=role_id, page=page, page_size=page_size)


@router.post("", response_model=UserOut)
async def create_user(
    payload: UserCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("users", write=True)),
):
    try:
        created = await UserService.create_user(db, payload)
    except ValueError as e:
        raise HTTPException(409, str(e))
    request_id = getattr(request.state, "request_id", None)
    await record_audit(db, current_user, "create", "user", resource_id=created.id, details=f"email={created.email}", request_id=request_id)
    return created


@router.put("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: int,
    payload: UserUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("users", write=True)),
):
    updated = await UserService.update_user(db, user_id, payload)
    if not updated:
        raise HTTPException(404, "Not found")
    request_id = getattr(request.state, "request_id", None)
    details = ", ".join(k for k in payload.model_dump(exclude_unset=True).keys())
    await record_audit(db, current_user, "update", "user", resource_id=user_id, details=details or "user", request_id=request_id)
    return updated
