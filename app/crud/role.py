from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.permission import Permission, Role, RolePermission
from app.models.user import User


async def list_permissions(db: AsyncSession) -> list[Permission]:
    result = await db.execute(select(Permission).order_by(Permission.code))
    return list(result.scalars().all())


async def list_roles(
    db: AsyncSession, skip: int = 0, limit: int = 20, q: str | None = None
) -> tuple[list[Role], int]:
    base = select(Role)
    if q:
        like = f"%{q}%"
        base = base.where(Role.name.ilike(like))
    count_result = await db.execute(select(func.count()).select_from(base.subquery()))
    total = count_result.scalar() or 0
    result = await db.execute(
        base.options(joinedload(Role.permissions).joinedload(RolePermission.permission))
        .order_by(Role.id)
        .offset(skip)
        .limit(limit)
    )
    return list(result.unique().scalars().all()), total


async def get_role(db: AsyncSession, role_id: int) -> Role | None:
    result = await db.execute(
        select(Role)
        .options(joinedload(Role.permissions).joinedload(RolePermission.permission))
        .where(Role.id == role_id)
    )
    return result.unique().scalar_one_or_none()


async def get_role_by_name(db: AsyncSession, name: str) -> Role | None:
    result = await db.execute(select(Role).where(Role.name == name))
    return result.scalar_one_or_none()


async def get_role_by_name_excluding(db: AsyncSession, name: str, exclude_id: int) -> Role | None:
    result = await db.execute(select(Role).where(Role.name == name, Role.id != exclude_id))
    return result.scalar_one_or_none()


async def create_role(db: AsyncSession, name: str, permission_codes: list[str]) -> Role:
    role = Role(name=name)
    db.add(role)
    await db.flush()
    await _set_role_permissions(db, role, permission_codes)
    await db.commit()
    await db.refresh(role)
    return role


async def update_role(db: AsyncSession, role: Role, name: str | None = None, permission_codes: list[str] | None = None) -> Role:
    if name is not None:
        role.name = name
    if permission_codes is not None:
        await _set_role_permissions(db, role, permission_codes)
    await db.commit()
    await db.refresh(role)
    return role


async def _set_role_permissions(db: AsyncSession, role: Role, codes: list[str]) -> None:
    await db.execute(delete(RolePermission).where(RolePermission.role_id == role.id))
    if not codes:
        return
    result = await db.execute(select(Permission).where(Permission.code.in_(codes)))
    perms = result.scalars().all()
    for p in perms:
        db.add(RolePermission(role_id=role.id, permission_id=p.id))


async def delete_role(db: AsyncSession, role: Role) -> None:
    result = await db.execute(select(User).where(User.role_id == role.id))
    user_count = len(result.scalars().all())
    if user_count > 0:
        raise ValueError(f"Cannot delete role: {user_count} user(s) have this role")
    await db.delete(role)
    await db.commit()
