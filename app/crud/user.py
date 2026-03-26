from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.permission import Role
from app.core.security import hash_password


async def get_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def update_last_login(db: AsyncSession, user: User) -> None:
    """Update user's last_logged_in_at timestamp. Caller should have user loaded."""
    user.last_logged_in_at = datetime.now(timezone.utc)
    await db.commit()


async def _role_id_by_name(db: AsyncSession, name: str) -> int:
    result = await db.execute(select(Role).where(Role.name == name))
    r = result.scalar_one_or_none()
    if not r:
        raise ValueError(f"Unknown role: {name}")
    return r.id


async def create(db: AsyncSession, name: str, email: str, password: str, role: str = "Staff") -> User:
    role_id = await _role_id_by_name(db, role)
    u = User(name=name, email=email, role_id=role_id, password_hash=hash_password(password))
    db.add(u)
    await db.commit()
    await db.refresh(u)
    return u


def _users_base_query(q: str | None = None, role_id: int | None = None):
    stmt = select(User)
    if q:
        like = f"%{q}%"
        stmt = stmt.where((User.name.ilike(like)) | (User.email.ilike(like)))
    if role_id is not None:
        stmt = stmt.where(User.role_id == role_id)
    return stmt


async def list_users(
    db: AsyncSession,
    q: str | None = None,
    role_id: int | None = None,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[User], int]:
    base = _users_base_query(q=q, role_id=role_id)
    count_result = await db.execute(select(func.count()).select_from(base.subquery()))
    total = count_result.scalar() or 0
    stmt = base.order_by(User.id.desc()).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all()), total


async def update(db: AsyncSession, user: User, **fields) -> User:
    if "role" in fields:
        role_name = fields.pop("role")
        if role_name is not None:
            fields["role_id"] = await _role_id_by_name(db, role_name)
    for k, v in fields.items():
        if v is not None:
            setattr(user, k, v)
    await db.commit()
    await db.refresh(user)
    return user
