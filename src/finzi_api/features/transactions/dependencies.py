from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from finzi_api.infrastructure.database.PostgresClient import get_session

from .implementation import PostgresTransactionRepository
from .interfaces import ITransactionRepository
from .service import TransactionService


def get_postgres_transaction_repository(
    session: Annotated[Session, Depends(get_session)],
) -> ITransactionRepository:
    return PostgresTransactionRepository(session)


def get_transaction_service(
    transaction_repository: Annotated[
        ITransactionRepository, Depends(get_postgres_transaction_repository)
    ],
) -> TransactionService:
    return TransactionService(transaction_repository)
