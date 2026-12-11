from abc import ABC, abstractmethod
from typing import BinaryIO


class IReceiptFileStorage(ABC):
    """Contract for storing receipt files."""

    @abstractmethod
    def save(self, key: str, fileobj: BinaryIO, content_type: str) -> None:
        """Store a receipt file.

        Args:
            key: Unique storage path for the file, for example
                ``receipts/<uuid>.png``. Saving to an existing key
                overwrites that file.
            fileobj: Binary stream with the file contents, read from the
                start.
            content_type: MIME type of the file, for example
                ``image/png``. It is stored with the file and returned
                when the file is downloaded.

        Raises:
            AppError: If the file could not be stored.
        """


class IReceiptRepository(ABC):
    """Contract for persisting receipt records (metadata about uploaded files)."""

    @abstractmethod
    def create(self, receipt_id: str, user_id: str | None, file_url: str, status: str) -> None:
        """Insert a new receipt record.

        Args:
            receipt_id: Unique id of the receipt, a UUID string.
            user_id: Id of the user who uploaded the receipt, a UUID string.
                ``None`` until users exist.
            file_url: Location of the stored file, here the S3 key such as
                ``receipts/<uuid>.png``.
            status: Processing state of the receipt, for example ``uploaded``.

        Raises:
            AppError: If the record could not be saved.
        """
