from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from finzi_api.infrastructure.database.PostgresClient import get_session
from finzi_api.infrastructure.storage.S3Client import get_s3_client

from .implementation import PostgresReceiptRepository, S3ReceiptFileStorage
from .interfaces import IReceiptFileStorage, IReceiptRepository
from .service import ReceiptService


def get_s3_file_storage() -> IReceiptFileStorage:
    return S3ReceiptFileStorage(get_s3_client())


def get_postgres_receipt_repository(
    session: Annotated[Session, Depends(get_session)],
) -> IReceiptRepository:
    return PostgresReceiptRepository(session)


def get_receipt_service(
    file_storage: Annotated[IReceiptFileStorage, Depends(get_s3_file_storage)],
    receipt_repository: Annotated[IReceiptRepository, Depends(get_postgres_receipt_repository)],
) -> ReceiptService:
    return ReceiptService(file_storage, receipt_repository)
