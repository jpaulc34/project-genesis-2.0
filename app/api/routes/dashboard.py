from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.schemas.dashboard import DashboardSummary
from app.services import DashboardService

router = APIRouter(prefix="/dashboard", dependencies=[Depends(require_permission("dashboard", write=False))])


@router.get("/summary", response_model=DashboardSummary)
async def get_summary(db: AsyncSession = Depends(get_db)):
    return await DashboardService.get_summary_cached(db)


@router.get("/low-stock")
async def low_stock(db: AsyncSession = Depends(get_db)):
    return await DashboardService.get_low_stock_cached(db)
