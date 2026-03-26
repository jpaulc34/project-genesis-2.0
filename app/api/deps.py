from fastapi import Depends, HTTPException, status
import jwt
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi.security import OAuth2PasswordBearer

from app.db.session import AsyncSessionLocal
from app.core.config import settings
from app.core.security import ALGORITHM
from app.core.permissions import can_read, can_write
from app.core.token_revocation import is_token_revoked
from app.models.user import User
from app.models.permission import Role, RolePermission

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_db():
    async with AsyncSessionLocal() as db:
        yield db


async def get_current_user(db: AsyncSession = Depends(get_db), token: str = Depends(oauth2_scheme)) -> User:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
        sub = payload.get("sub")
        if not sub:
            raise ValueError("missing sub")
        jti = payload.get("jti")
        if jti and await is_token_revoked(jti):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token revoked")
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    result = await db.execute(
        select(User)
        .options(
            joinedload(User.role).selectinload(Role.permissions).joinedload(RolePermission.permission)
        )
        .where(User.email == sub)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is inactive")
    return user


def require_role(*roles: str):
    def _guard(user: User = Depends(get_current_user)):
        if user.role.name not in roles:
            raise HTTPException(status_code=403, detail="Forbidden")
        return user
    return _guard


def require_permission(scope: str, *, write: bool = False):
    """Require permission on scope. Write implies read: use write=True for mutating ops."""

    def _guard(user: User = Depends(get_current_user)):
        if write:
            allowed = can_write(user, scope)
        else:
            allowed = can_read(user, scope)
        if not allowed:
            raise HTTPException(status_code=403, detail="Forbidden")
        return user
    return _guard
