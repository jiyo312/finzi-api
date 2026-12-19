import io
import logging
import uuid
from typing import BinaryIO

from finzi_api.core.errors import (
    AppError,
    BadRequestError,
    NotFoundError,
    PayloadTooLargeError,
    UnsupportedMediaTypeError,
)

from finzi_api.features.categories.service import CategoryService
from finzi_api.features.currencies.schemas import CurrencyResponse
from finzi_api.features.currencies.service import CurrencyService

from .interfaces import (
    IReceiptFileStorage,
    IReceiptLLM,
    IReceiptRepository,
    IReceiptTextExtractor,
)
from .schemas import (
    ReceiptDetailResponse,
    ReceiptExtractionResponse,
    ReceiptResetResponse,
    ReceiptResponse,
    ReceiptStructureResponse,
    StructuredReceipt,
    StructuredReceiptResult,
)

logger = logging.getLogger(__name__)

MAX_RECEIPT_SIZE = 10 * 1024 * 1024  # 10 MB

STATUS_UPLOADED = "uploaded"
STATUS_EXTRACTED = "extracted"
STATUS_STRUCTURED = "structured"
STATUS_FAILED = "failed"

# Files kept per receipt under users/<user_id>/receipts/<receipt_id>/
UPLOADED_RECEIPT_NAME = "uploaded_receipt"
EXTRACTED_TEXT_NAME = "extracted_text.txt"
STRUCTURED_OUTPUT_NAME = "structured_output.json"


def _receipt_key(
    user_id: uuid.UUID | str, receipt_id: uuid.UUID | str, name: str
) -> str:
    # Under the owner's id, so everything a user stored can be found (and deleted) by prefix
    return f"users/{user_id}/receipts/{receipt_id}/{name}"


def _key_beside(receipt_key: str, name: str) -> str:
    # A file kept next to the uploaded one. It uses the uploaded file's own folder, so a
    # receipt uploaded under an older layout (receipts/<receipt_id>/ or
    # receipts/<user_id>/<receipt_id>/) still works.
    return f"{receipt_key.rsplit('/', 1)[0]}/{name}"


# The vision extractor reads images only; PDFs would need converting to images first
EXTRACTABLE_EXTENSIONS = (".jpg", ".png")

ALLOWED_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "application/pdf": ".pdf",
}


class ReceiptService:
    def __init__(
        self,
        file_storage: IReceiptFileStorage,
        receipt_repository: IReceiptRepository,
        text_extractor: IReceiptTextExtractor | None = None,
        receipt_llm: IReceiptLLM | None = None,
        currency_service: CurrencyService | None = None,
        category_service: CategoryService | None = None,
    ):
        # Keep the file storage, the database, the OCR, the LLM and the currencies this
        # service works through. The OCR, LLM and currency service are optional so that
        # upload and get don't load the OCR model or need an OpenAI key.
        self._file_storage = file_storage
        self._receipt_repository = receipt_repository
        self._text_extractor = text_extractor
        self._receipt_llm = receipt_llm
        self._currency_service = currency_service
        self._category_service = category_service

    def upload(
        self, user_id: uuid.UUID, filename: str, content_type: str, fileobj: BinaryIO
    ) -> ReceiptResponse:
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

        # Save the file under a new random key: users/<user_id>/receipts/<uuid>/uploaded_receipt<extension>
        receipt_id = str(uuid.uuid4())
        key = _receipt_key(user_id, receipt_id, f"{UPLOADED_RECEIPT_NAME}{extension}")
        self._file_storage.save(key, io.BytesIO(data), content_type)

        # Record the S3 key in the receipts table, owned by the uploading user
        self._receipt_repository.create(
            receipt_id=receipt_id,
            user_id=str(user_id),
            file_url=key,
            status=STATUS_UPLOADED,
        )

        # Return the stored receipt's details, with the size in bytes
        return ReceiptResponse(
            id=receipt_id,
            key=key,
            filename=filename,
            content_type=content_type,
            size=len(data),
        )

    def list_all(
        self, user_id: uuid.UUID, limit: int, offset: int
    ) -> list[ReceiptDetailResponse]:
        # The user's receipts, newest first
        return self._receipt_repository.list_all(user_id, limit, offset)

    def _resolve_currency(
        self,
        structured: StructuredReceipt,
        currencies: list[CurrencyResponse],
        default_currency_code: str,
    ) -> StructuredReceipt:
        if self._currency_service is None:
            raise RuntimeError("ReceiptService was built without currencies")

        # Accept only a code that is in the table, so the LLM can't invent a currency
        allowed = {c.currency_code for c in currencies}
        code = (
            structured.currency_code.strip().upper()
            if structured.currency_code
            else None
        )
        if code in allowed:
            return structured.model_copy(update={"currency_code": code})

        # No usable code: fall back to the default currency and say why
        fallback = self._currency_service.default_currency(default_currency_code)
        if code is None:
            reason = f"No currency clue on the receipt, so the default currency {fallback.currency_code} was used"
        else:
            reason = (
                f"The receipt suggested {code}, which is not an available currency, "
                f"so the default currency {fallback.currency_code} was used"
            )
        return structured.model_copy(
            update={
                "currency_code": fallback.currency_code,
                "currency_inference_reason": reason,
            }
        )

    def _with_category(
        self, user_id: uuid.UUID, structured: StructuredReceipt
    ) -> StructuredReceiptResult:
        # Ask the AI to pick one of the user's expense categories. This is only a suggestion
        # for the review screen, so a failure here doesn't fail the receipt: the user can
        # pick the category themselves.
        result = StructuredReceiptResult(**structured.model_dump())
        if self._category_service is None:
            return result
        try:
            suggestion = self._category_service.suggest_for_purchase(
                user_id, structured.merchant, [item.name for item in structured.items]
            )
        except AppError:
            logger.warning("Could not suggest a category for a receipt", exc_info=True)
            return result
        return result.model_copy(
            update={
                "category_id": suggestion.category.id,
                "category_name": suggestion.category.name,
                "category_inference_reason": suggestion.reason,
            }
        )

    def reset(self) -> ReceiptResetResponse:
        # Delete every receipt file under receipts/ and every receipt row (testing only)
        deleted_files = self._file_storage.delete_all()
        deleted_receipts = self._receipt_repository.delete_all()
        return ReceiptResetResponse(
            deleted_receipts=deleted_receipts, deleted_files=deleted_files
        )

    def get(self, user_id: uuid.UUID, receipt_id: uuid.UUID) -> ReceiptDetailResponse:
        # Look the receipt up by id; 404 when it doesn't exist or belongs to another user
        receipt = self._receipt_repository.get(user_id, receipt_id)
        if receipt is None:
            raise NotFoundError("Receipt not found")
        return receipt

    def extract(
        self, user_id: uuid.UUID, receipt_id: uuid.UUID
    ) -> ReceiptExtractionResponse:
        if self._text_extractor is None:
            raise RuntimeError("ReceiptService was built without a text extractor")

        # Find the user's receipt (404) and allow only image files (415)
        receipt = self.get(user_id, receipt_id)
        if not receipt.key.lower().endswith(EXTRACTABLE_EXTENSIONS):
            raise UnsupportedMediaTypeError(
                "Text extraction supports JPG and PNG receipts only"
            )

        # Read the file from storage and run OCR; mark the receipt failed if OCR errors
        image = self._file_storage.load(receipt.key)
        try:
            lines = self._text_extractor.extract(image)
        except Exception:
            self._receipt_repository.update_extraction(receipt_id, STATUS_FAILED, None)
            raise

        # Join the lines into one text and store it next to the uploaded file, as extracted_text.txt
        text = "\n".join(line.text for line in lines)
        self._file_storage.save(
            _key_beside(receipt.key, EXTRACTED_TEXT_NAME),
            io.BytesIO(text.encode("utf-8")),
            "text/plain; charset=utf-8",
        )

        # Mark the receipt extracted now that OCR succeeded and the text is stored;
        # structuring the text is a separate step (see structure)
        self._receipt_repository.update_extraction(receipt_id, STATUS_EXTRACTED, None)

        # Return the extraction result
        return ReceiptExtractionResponse(
            id=receipt_id, status=STATUS_EXTRACTED, text=text, lines=lines
        )

    def structure(
        self,
        user_id: uuid.UUID,
        receipt_id: uuid.UUID,
        default_currency_code: str,
    ) -> ReceiptStructureResponse:
        if self._receipt_llm is None or self._currency_service is None:
            raise RuntimeError(
                "ReceiptService was built without a receipt LLM or currencies"
            )

        # Find the user's receipt (404) and require that its text was extracted first (400)
        receipt = self.get(user_id, receipt_id)
        if receipt.status not in (STATUS_EXTRACTED, STATUS_STRUCTURED):
            raise BadRequestError("Extract the receipt text before structuring it")

        # Read the OCR text saved by extract and reject empty text (400)
        text = self._file_storage.load(
            _key_beside(receipt.key, EXTRACTED_TEXT_NAME)
        ).decode("utf-8")
        if not text.strip():
            raise BadRequestError("Receipt text is empty")

        # Let the LLM read the receipt fields from the text. If it errors, return a
        # "failed" response to the UI and leave the stored receipt "extracted" for a retry
        currencies = self._currency_service.list_all()
        try:
            structured = self._receipt_llm.structure(text, currencies)
        except AppError as exc:
            return ReceiptStructureResponse(
                id=receipt_id, status=STATUS_FAILED, data=None, error=str(exc)
            )

        # The LLM may return no currency, or one that isn't in the table. Then the user's
        # default is used, and the reason says so.
        structured = self._resolve_currency(
            structured, currencies, default_currency_code
        )

        # Store the structured fields next to the uploaded file, as structured_output.json
        # and on the receipt record as JSON, then mark the receipt "structured"
        self._file_storage.save(
            _key_beside(receipt.key, STRUCTURED_OUTPUT_NAME),
            io.BytesIO(structured.model_dump_json().encode("utf-8")),
            "application/json",
        )
        self._receipt_repository.update_extraction(
            receipt_id, STATUS_STRUCTURED, structured.model_dump(mode="json")
        )

        # Return the structured receipt with the category the AI picked, for the user to check
        result = self._with_category(user_id, structured)
        return ReceiptStructureResponse(
            id=receipt_id, status=STATUS_STRUCTURED, data=result
        )
