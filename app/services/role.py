"""Role service: permissions, list, get, create, update, delete roles (with audit)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record as record_audit
from app.crud import role as role_crud
from app.models.permission import Role
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.role import PermissionOut, RoleCreate, RoleOut, RoleUpdate


def _role_to_out(role: Role) -> RoleOut:
    codes = [rp.permission.code for rp in role.permissions]
    return RoleOut(id=role.id, name=role.name, permission_codes=codes)


class RoleService:
    """Orchestrates role and permission operations; records audit for mutations."""

    @staticmethod
    async def list_permissions(db: AsyncSession) -> list[PermissionOut]:
        perms = await role_crud.list_permissions(db)
        return [PermissionOut.model_validate(p) for p in perms]

    @staticmethod
    async def list_roles(
        db: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        q: str | None = None,
    ) -> PaginatedResponse[RoleOut]:
        page_size = min(page_size, 100)
        skip = (page - 1) * page_size
        roles, total = await role_crud.list_roles(
            db, skip=skip, limit=page_size, q=q
        )
        total_pages = (total + page_size - 1) // page_size if page_size else 0
        return PaginatedResponse[RoleOut](
            results=[_role_to_out(r) for r in roles],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    async def get_role(db: AsyncSession, role_id: int) -> RoleOut | None:
        role = await role_crud.get_role(db, role_id)
        return _role_to_out(role) if role else None

    @staticmethod
    async def create_role(
        db: AsyncSession,
        payload: RoleCreate,
        *,
        current_user: User,
        request_id: str | None = None,
    ) -> RoleOut:
        existing = await role_crud.get_role_by_name(db, payload.name)
        if existing:
            raise ValueError("Role with this name already exists")
        role = await role_crud.create_role(db, name=payload.name, permission_codes=payload.permission_codes)
        await record_audit(db, current_user, "create", "role", resource_id=role.id, details=role.name, request_id=request_id)
        loaded = await role_crud.get_role(db, role.id)
        return _role_to_out(loaded)

    @staticmethod
    async def update_role(
        db: AsyncSession,
        role_id: int,
        payload: RoleUpdate,
        *,
        current_user: User,
        request_id: str | None = None,
    ) -> RoleOut | None:
        role = await role_crud.get_role(db, role_id)
        if not role:
            return None
        if payload.name is not None:
            other = await role_crud.get_role_by_name_excluding(db, payload.name, exclude_id=role_id)
            if other:
                raise ValueError("Role with this name already exists")
        await role_crud.update_role(db, role, name=payload.name, permission_codes=payload.permission_codes)
        loaded = await role_crud.get_role(db, role_id)
        await record_audit(db, current_user, "update", "role", resource_id=role_id, details=loaded.name, request_id=request_id)
        return _role_to_out(loaded)

    @staticmethod
    async def delete_role(
        db: AsyncSession,
        role_id: int,
        *,
        current_user: User,
        request_id: str | None = None,
    ) -> None:
        role = await role_crud.get_role(db, role_id)
        if not role:
            raise ValueError("Not found")
        name = role.name
        await role_crud.delete_role(db, role)
        await record_audit(db, current_user, "delete", "role", resource_id=role_id, details=name, request_id=request_id)
