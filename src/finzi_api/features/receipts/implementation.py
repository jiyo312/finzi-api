import uuid
from typing import BinaryIO

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from finzi_api.core.errors import AppError
from finzi_api.infrastructure.storage.S3Client import S3Client

from .interfaces import IReceiptFileStorage, IReceiptRepository
from .models import Receipt


class PostgresReceiptRepository(IReceiptRepository):
    """Stores receipt records in the Postgres ``receipts`` table."""

    def __init__(self, session: Session):
        self._session = session

    def create(self, receipt_id: str, user_id: str | None, file_url: str, status: str) -> None:
        receipt = Receipt(
            id=uuid.UUID(receipt_id),
            user_id=uuid.UUID(user_id) if user_id else None,
            file_url=file_url,
            status=status,
        )
        try:
            self._session.add(receipt)
            self._session.commit()
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to save receipt record") from exc


class S3ReceiptFileStorage(IReceiptFileStorage):
    """Stores receipt files in S3."""

    def __init__(self, client: S3Client):
        self._client = client

    def save(self, key: str, fileobj: BinaryIO, content_type: str) -> None:
        self._client.upload(key, fileobj, content_type)
