from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import settings
from app.core.rate_limit import limiter
from app.schemas.auth import LoginRequest, RefreshRequest, TokenResponse
from app.services.auth import AuthService

router = APIRouter(prefix="/auth")


@router.post("/login", response_model=TokenResponse)
@limiter.limit(settings.RATE_LIMIT_LOGIN)
async def login(
    request: Request,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await AuthService.login(
            db,
            payload,
            request_id=getattr(request.state, "request_id", None),
        )
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit(settings.RATE_LIMIT_LOGIN)
async def refresh(request: Request, payload: RefreshRequest):
    """Exchange a valid refresh token for a new access token and refresh token (rotation)."""
    try:
        return await AuthService.refresh(payload)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))


@router.post("/logout")
async def logout(request: Request):
    """If Authorization header is present, revoke the token. Otherwise no-op. Always 200."""
    auth = request.headers.get("Authorization")
    token = auth[7:] if auth and auth.startswith("Bearer ") else None
    await AuthService.logout(token)
    return {"ok": True}
