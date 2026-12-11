import io
import uuid
from typing import BinaryIO

from finzi_api.core.errors import (
    BadRequestError,
    PayloadTooLargeError,
    UnsupportedMediaTypeError,
)

from .interfaces import IReceiptFileStorage, IReceiptRepository
from .schemas import ReceiptResponse

MAX_RECEIPT_SIZE = 10 * 1024 * 1024  # 10 MB

STATUS_UPLOADED = "uploaded"

ALLOWED_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "application/pdf": ".pdf",
}


class ReceiptService:
    def __init__(self, file_storage: IReceiptFileStorage, receipt_repository: IReceiptRepository):
        # Keep the file storage and the database that this service saves receipts through
        self._file_storage = file_storage
        self._receipt_repository = receipt_repository

    def upload(self, filename: str, content_type: str, fileobj: BinaryIO) -> ReceiptResponse:
        # Only allow known MIME types, which also gives the file extension (415)
        extension = ALLOWED_CONTENT_TYPES.get(content_type)
        if extension is None:
            raise UnsupportedMediaTypeError(f"Unsupported file type: {content_type}")

        # Read up to 1 byte past 10 MB, then reject empty (400) or oversize (413) files
        data = fileobj.read(MAX_RECEIPT_SIZE + 1)
        if not data:
            raise BadRequestError("File is empty")
        if len(data) > MAX_RECEIPT_SIZE:
            raise PayloadTooLargeError("File exceeds the 10 MB limit")

        # Save the file under a new random key: receipts/<uuid><extension>
        receipt_id = str(uuid.uuid4())
        key = f"receipts/{receipt_id}{extension}"
        self._file_storage.save(key, io.BytesIO(data), content_type)

        # Record the S3 key in the receipts table; user_id is None until users exist
        self._receipt_repository.create(
            receipt_id=receipt_id, user_id=None, file_url=key, status=STATUS_UPLOADED
        )

        # Return the stored receipt's details, with the size in bytes
        return ReceiptResponse(
            id=receipt_id,
            key=key,
            filename=filename,
            content_type=content_type,
            size=len(data),
        )
