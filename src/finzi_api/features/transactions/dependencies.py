from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from finzi_api.features.categories.dependencies import get_category_read_service
from finzi_api.features.categories.service import CategoryService
from finzi_api.features.currencies.dependencies import get_currency_service
from finzi_api.features.currencies.service import CurrencyService
from finzi_api.infrastructure.database.PostgresClient import get_session

from .implementation import PostgresTransactionRepository
from .interfaces import ITransactionRepository
from .service import TransactionService


def get_postgres_transaction_repository(
    session: Annotated[Session, Depends(get_session)],
) -> ITransactionRepository:
    return PostgresTransactionRepository(session)


def get_transaction_read_service(
    transaction_repository: Annotated[
        ITransactionRepository, Depends(get_postgres_transaction_repository)
    ],
) -> TransactionService:
    # For reading only: no category service, so no OpenAI key is needed
    return TransactionService(transaction_repository)


def get_transaction_service(
    transaction_repository: Annotated[
        ITransactionRepository, Depends(get_postgres_transaction_repository)
    ],
    category_service: Annotated[CategoryService, Depends(get_category_read_service)],
    currency_service: Annotated[CurrencyService, Depends(get_currency_service)],
) -> TransactionService:
    return TransactionService(
        transaction_repository, category_service, currency_service
    )
