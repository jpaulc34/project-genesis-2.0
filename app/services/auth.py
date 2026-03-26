"""Auth service: login, refresh, logout."""

import jwt

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging_config import get_logger
from app.core.security import (
    ALGORITHM,
    create_access_token,
    create_refresh_token,
    verify_password,
    token_ttl_seconds,
    refresh_token_ttl_seconds,
)
from app.core.token_revocation import revoke_token
from app.core.refresh_token_store import store_refresh_token, consume_refresh_token
from app.core.audit import record as record_audit
from app.crud.user import get_by_email, update_last_login
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse, RefreshRequest

logger = get_logger(__name__)


class AuthService:
    """Handles authentication flows: login, refresh, logout."""

    @staticmethod
    async def login(
        db: AsyncSession,
        payload: LoginRequest,
        *,
        request_id: str | None = None,
    ) -> TokenResponse:
        """Authenticate user and return tokens. Raises ValueError for invalid/inactive."""
        user: User | None = await get_by_email(db, payload.email)
        if not user or not verify_password(payload.password, user.password_hash):
            logger.warning("Login failed for email=%s", payload.email)
            raise ValueError("Invalid credentials")
        if not user.is_active:
            logger.warning("Login rejected: inactive account email=%s", payload.email)
            raise ValueError("Account is inactive")

        await update_last_login(db, user)
        await record_audit(db, user, "login", "auth", request_id=request_id)
        logger.info("Login success for email=%s", user.email)

        access_token = create_access_token(subject=user.email)
        refresh_token = create_refresh_token(subject=user.email)
        try:
            rt_payload = jwt.decode(refresh_token, settings.SECRET_KEY, algorithms=[ALGORITHM])
            await store_refresh_token(
                rt_payload["jti"],
                rt_payload["sub"],
                refresh_token_ttl_seconds(rt_payload),
            )
        except Exception:
            pass  # If Redis down, still return tokens; refresh may fail later

        return TokenResponse(access_token=access_token, refresh_token=refresh_token)

    @staticmethod
    async def refresh(payload: RefreshRequest) -> TokenResponse:
        """Exchange refresh token for new tokens. Raises ValueError if invalid."""
        try:
            rt_payload = jwt.decode(
                payload.refresh_token,
                settings.SECRET_KEY,
                algorithms=[ALGORITHM],
            )
        except jwt.PyJWTError:
            raise ValueError("Invalid refresh token")
        if rt_payload.get("type") != "refresh":
            raise ValueError("Invalid refresh token")
        jti = rt_payload.get("jti")
        sub = rt_payload.get("sub")
        if not jti or not sub:
            raise ValueError("Invalid refresh token")
        if not await consume_refresh_token(jti, sub):
            raise ValueError("Refresh token already used or expired")

        access_token = create_access_token(subject=sub)
        new_refresh = create_refresh_token(subject=sub)
        try:
            new_rt_payload = jwt.decode(new_refresh, settings.SECRET_KEY, algorithms=[ALGORITHM])
            await store_refresh_token(
                new_rt_payload["jti"],
                new_rt_payload["sub"],
                refresh_token_ttl_seconds(new_rt_payload),
            )
        except Exception:
            pass
        return TokenResponse(access_token=access_token, refresh_token=new_refresh)

    @staticmethod
    async def logout(token: str | None) -> None:
        """Revoke token if present. No-op otherwise."""
        if not token:
            return
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
            jti = payload.get("jti")
            if jti:
                ttl = token_ttl_seconds(payload)
                await revoke_token(jti, ttl)
        except jwt.PyJWTError:
            pass
