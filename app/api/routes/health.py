"""Health check endpoints for load balancers and orchestration."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import settings
from app.core.logging_config import get_logger

router = APIRouter(prefix="/health", tags=["health"])
logger = get_logger(__name__)


@router.get("/live")
async def liveness() -> dict:
    """Liveness probe: is the process running? No DB required."""
    return {"status": "ok"}


@router.get("/ready")
async def readiness(db: AsyncSession = Depends(get_db)):
    """Readiness probe: can we serve traffic? Returns 503 if DB is down."""
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception as e:
        logger.warning("Readiness check failed: %s", e)
        content: dict = {"status": "degraded", "database": "disconnected"}
        if not settings.is_production:
            content["detail"] = str(e)
        return JSONResponse(status_code=503, content=content)
