import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, PlainSerializer

# Kept as Decimal in Python for exact money math, written as a JSON number
# (645.0, not "645.00") so it matches the extracted_data format
Money = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


class ReceiptResponse(BaseModel):
    id: str
    key: str
    filename: str
    content_type: str
    size: int


class ReceiptDetailResponse(BaseModel):
    id: uuid.UUID
    key: str
    status: str
    extracted_data: dict[str, Any] | None
    created_at: datetime | None


class ExtractedLine(BaseModel):
    text: str
    confidence: float
    bbox: list[list[float]]


class ReceiptExtractionResponse(BaseModel):
    id: uuid.UUID
    status: str
    text: str
    lines: list[ExtractedLine]


class StructuredReceiptItem(BaseModel):
    name: str
    amount: Money


class StructuredReceipt(BaseModel):
    """Receipt fields read from the OCR text. Stored as ``receipts.extracted_data``."""

    merchant: str
    transaction_date: date
    total_amount: Money
    items: list[StructuredReceiptItem]


class ReceiptResetResponse(BaseModel):
    deleted_receipts: int
    deleted_files: int


class ReceiptStructureResponse(BaseModel):
    id: uuid.UUID
    status: str
    # None when structuring failed; error then holds the reason
    data: StructuredReceipt | None = None
    error: str | None = None
