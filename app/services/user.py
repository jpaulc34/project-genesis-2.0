"""User service: create, update, list users."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud import user as user_crud
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.user import UserCreate, UserOut, UserUpdate


class UserService:
    """Orchestrates user operations."""

    @staticmethod
    async def list_users(
        db: AsyncSession,
        q: str | None = None,
        role_id: int | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[UserOut]:
        page_size = min(page_size, 100)
        skip = (page - 1) * page_size
        users, total = await user_crud.list_users(
            db, q=q, role_id=role_id, skip=skip, limit=page_size
        )
        total_pages = (total + page_size - 1) // page_size if page_size else 0
        return PaginatedResponse[UserOut](
            results=[UserOut.model_validate(u) for u in users],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    async def get_user(db: AsyncSession, user_id: int) -> User | None:
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def create_user(db: AsyncSession, payload: UserCreate) -> UserOut:
        """Create user. Raises ValueError if email exists."""
        existing = await user_crud.get_by_email(db, payload.email)
        if existing:
            raise ValueError("Email already exists")
        created = await user_crud.create(
            db,
            name=payload.name,
            email=payload.email,
            password=payload.password,
            role=payload.role,
        )
        return UserOut.model_validate(created)

    @staticmethod
    async def update_user(
        db: AsyncSession,
        user_id: int,
        payload: UserUpdate,
    ) -> UserOut | None:
        result = await db.execute(select(User).where(User.id == user_id))
        u = result.scalar_one_or_none()
        if not u:
            return None
        updated = await user_crud.update(db, u, **payload.model_dump(exclude_unset=True))
        return UserOut.model_validate(updated)
