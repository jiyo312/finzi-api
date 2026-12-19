import uuid
from abc import ABC, abstractmethod
from typing import Any, BinaryIO

from finzi_api.features.currencies.schemas import CurrencyResponse

from .schemas import ExtractedLine, ReceiptDetailResponse, StructuredReceipt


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

    @abstractmethod
    def load(self, key: str) -> bytes:
        """Read a stored receipt file.

        Args:
            key: Storage path the file was saved under.

        Returns:
            The file contents.

        Raises:
            AppError: If the file could not be read.
        """

    @abstractmethod
    def delete_all(self) -> int:
        """Delete every stored receipt file.

        Returns:
            The number of files deleted.

        Raises:
            AppError: If the files could not be deleted.
        """


class IReceiptRepository(ABC):
    """Contract for persisting receipt records (metadata about uploaded files)."""

    @abstractmethod
    def create(
        self, receipt_id: str, user_id: str | None, file_url: str, status: str
    ) -> None:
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

    @abstractmethod
    def get(
        self, user_id: uuid.UUID, receipt_id: uuid.UUID
    ) -> ReceiptDetailResponse | None:
        """Find a receipt record by id, only if the user owns it.

        Args:
            user_id: Id of the user asking. Receipts of other users are not returned.
            receipt_id: Unique id of the receipt.

        Returns:
            The receipt record, or ``None`` if the user has no receipt with that id.

        Raises:
            AppError: If the record could not be read.
        """

    @abstractmethod
    def list_all(
        self, user_id: uuid.UUID, limit: int, offset: int
    ) -> list[ReceiptDetailResponse]:
        """Read the user's receipt records, newest first.

        Args:
            user_id: Id of the user whose receipts are read.
            limit: Maximum number of records to return.
            offset: Number of records to skip, for paging.

        Returns:
            The receipt records. Empty if there are none in that range.

        Raises:
            AppError: If the records could not be read.
        """

    @abstractmethod
    def update_extraction(
        self, receipt_id: uuid.UUID, status: str, extracted_data: dict[str, Any] | None
    ) -> None:
        """Save the result of a text extraction on a receipt record.

        Args:
            receipt_id: Unique id of the receipt.
            status: New processing state, ``extracted`` or ``failed``.
            extracted_data: The extraction result as JSON, or ``None`` on failure.

        Raises:
            AppError: If the record could not be updated.
        """

    @abstractmethod
    def delete_all(self) -> int:
        """Delete every receipt record, and the transactions that reference them.

        Returns:
            The number of receipt records deleted.

        Raises:
            AppError: If the records could not be deleted.
        """


class IReceiptTextExtractor(ABC):
    """Contract for reading text from a receipt image."""

    @abstractmethod
    def extract(self, image: bytes) -> list[ExtractedLine]:
        """Read the text lines from an image.

        Args:
            image: The image file contents (JPG or PNG).

        Returns:
            The text lines found, in reading order.

        Raises:
            AppError: If the image could not be read.
        """


class IReceiptLLM(ABC):
    """Contract for turning OCR text into structured receipt fields."""

    @abstractmethod
    def structure(
        self, text: str, currencies: list[CurrencyResponse]
    ) -> StructuredReceipt:
        """Read the merchant, date, currency, total and items from receipt text.

        Args:
            text: The OCR text of the receipt, one line per text line,
                for example ``"GROCERY STORE\\nRice 250.00\\n..."``.
            currencies: The currencies the receipt may be in. The LLM is told to
                choose only from these.

        Returns:
            The structured receipt. ``currency_code`` is one of ``currencies``, or
            ``None`` when the receipt gives no clue; the caller then picks a default.
            For example::

                {
                    "merchant": "Grocery Store",
                    "transaction_date": "2026-12-09",
                    "total_amount": 645.00,
                    "currency_code": "PHP",
                    "currency_inference_reason": "The items are priced with the ₱ symbol",
                    "items": [{"name": "Rice", "quantity": null, "amount": 250.00}, ...]
                }

        Raises:
            AppError: If the text could not be structured.
        """
