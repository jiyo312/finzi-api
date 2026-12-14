from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from finzi_api.config import get_settings
from finzi_api.infrastructure.database.PostgresClient import get_session

from .implementation import PostgresCurrencyRepository
from .interfaces import ICurrencyRepository
from .service import CurrencyService


def get_postgres_currency_repository(
    session: Annotated[Session, Depends(get_session)],
) -> ICurrencyRepository:
    return PostgresCurrencyRepository(session)


def get_currency_service(
    currency_repository: Annotated[ICurrencyRepository, Depends(get_postgres_currency_repository)],
) -> CurrencyService:
    return CurrencyService(currency_repository, get_settings().default_currency)
