from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from finzi_api.infrastructure.database.PostgresClient import get_session

from .implementation import PostgresAnalyticsRepository
from .interfaces import IAnalyticsRepository
from .service import AnalyticsService


def get_postgres_analytics_repository(
    session: Annotated[Session, Depends(get_session)],
) -> IAnalyticsRepository:
    return PostgresAnalyticsRepository(session)


def get_analytics_service(
    analytics_repository: Annotated[
        IAnalyticsRepository, Depends(get_postgres_analytics_repository)
    ],
) -> AnalyticsService:
    return AnalyticsService(analytics_repository)
