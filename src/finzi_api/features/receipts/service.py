import io
import uuid
from typing import BinaryIO

from finzi_api.core.errors import (
    BadRequestError,
    NotFoundError,
    PayloadTooLargeError,
    UnsupportedMediaTypeError,
)

from .interfaces import (
    IReceiptFileStorage,
    IReceiptLLM,
    IReceiptRepository,
    IReceiptTextExtractor,
)
from .schemas import ReceiptDetailResponse, ReceiptExtractionResponse, ReceiptResponse

MAX_RECEIPT_SIZE = 10 * 1024 * 1024  # 10 MB

STATUS_UPLOADED = "uploaded"
STATUS_EXTRACTED = "extracted"
STATUS_FAILED = "failed"

# EasyOCR reads images only; PDFs would need converting to images first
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
    ):
        # Keep the file storage, the database, the OCR and the LLM this service works through.
        # The OCR and LLM are optional so that upload and get don't load the OCR model
        # or need an OpenAI key.
        self._file_storage = file_storage
        self._receipt_repository = receipt_repository
        self._text_extractor = text_extractor
        self._receipt_llm = receipt_llm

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

    def get(self, receipt_id: uuid.UUID) -> ReceiptDetailResponse:
        # Look the receipt up by id and return 404 when it does not exist
        receipt = self._receipt_repository.get(receipt_id)
        if receipt is None:
            raise NotFoundError("Receipt not found")
        return receipt

    def extract(self, receipt_id: uuid.UUID) -> ReceiptExtractionResponse:
        if self._text_extractor is None:
            raise RuntimeError("ReceiptService was built without a text extractor")
        if self._receipt_llm is None:
            raise RuntimeError("ReceiptService was built without a receipt LLM")

        # Find the receipt (404) and allow only image files (415)
        receipt = self.get(receipt_id)
        if not receipt.key.lower().endswith(EXTRACTABLE_EXTENSIONS):
            raise UnsupportedMediaTypeError("Text extraction supports JPG and PNG receipts only")

        # Read the file from storage and run OCR; mark the receipt failed if OCR errors
        image = self._file_storage.load(receipt.key)
        try:
            lines = self._text_extractor.extract(image)
        except Exception:
            self._receipt_repository.update_extraction(receipt_id, STATUS_FAILED, None)
            raise

        # Join the lines into one text and let the LLM read the receipt fields from it;
        # mark the receipt failed if the LLM errors
        text = "\n".join(line.text for line in lines)
        try:
            structured = self._receipt_llm.structure(text)
        except Exception:
            self._receipt_repository.update_extraction(receipt_id, STATUS_FAILED, None)
            raise

        # Save the structured fields on the receipt record as JSON
        self._receipt_repository.update_extraction(
            receipt_id, STATUS_EXTRACTED, structured.model_dump(mode="json")
        )

        # Return the extraction result
        return ReceiptExtractionResponse(
            id=receipt_id, status=STATUS_EXTRACTED, text=text, lines=lines
        )
