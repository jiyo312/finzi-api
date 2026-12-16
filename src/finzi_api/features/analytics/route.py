import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from finzi_api.core.authentication.dependencies import get_current_user_id

from .dependencies import get_analytics_service
from .schemas import MonthlySummary
from .service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/monthly-summary", response_model=MonthlySummary)
def monthly_summary(
    service: Annotated[AnalyticsService, Depends(get_analytics_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    year: Annotated[int, Query(ge=2000, le=2100)],
    month: Annotated[int, Query(ge=1, le=12)],
) -> MonthlySummary:
    # Income, expenses, savings, balance and per-category totals for one month,
    # separately for each currency
    return service.monthly_summary(user_id, year, month)
