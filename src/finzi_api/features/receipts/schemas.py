import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any

from pydantic import BaseModel, Field, PlainSerializer, field_validator

# Receipts dated before this year are treated as misread dates
MIN_RECEIPT_YEAR = 2000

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


class ReceiptExtractionResponse(BaseModel):
    id: uuid.UUID
    status: str
    text: str
    lines: list[ExtractedLine]


class StructuredReceiptItem(BaseModel):
    name: str
    # Required but nullable, so the LLM always answers it; null when the receipt prints
    # no quantity. POST /transactions decides what a missing quantity means.
    quantity: Money | None = Field(
        description="Number of units bought as printed on the receipt; null if not printed"
    )
    # The line total printed on the receipt (quantity times unit price)
    amount: Money

    @field_validator("quantity", mode="before")
    @classmethod
    def _unreadable_quantity_is_none(cls, value: Any) -> Any:
        # The quantity is optional and only informational: the line amount is the source of
        # truth. The LLM sometimes returns text instead of a number, such as "null", "n/a" or
        # a pack size like "28PCS/8CS". Treat any text that isn't a plain number as missing,
        # so one odd item doesn't fail the whole receipt.
        if isinstance(value, str):
            try:
                number = Decimal(value.strip())
            except InvalidOperation:
                return None
            # "NaN" and "Infinity" parse as decimals but are not quantities
            return number if number.is_finite() else None
        return value


class StructuredReceipt(BaseModel):
    """Receipt fields read from the OCR text. Stored as ``receipts.extracted_data``."""

    merchant: str
    # The description is sent to the LLM as part of the structured output schema
    transaction_date: date = Field(
        description="Date printed on the receipt, as YYYY-MM-DD with a four-digit year"
    )
    total_amount: Money
    # Required but nullable, so the LLM always answers it. The LLM returns a code from the
    # currencies table, or null when the receipt gives no clue; /structure then replaces
    # null (or a code that isn't in the table) with the default currency, so the saved
    # and returned receipt always has a code.
    currency_code: str | None = Field(
        description=(
            "ISO code of the receipt's currency, chosen only from the allowed currencies; "
            "null if the receipt gives no clue"
        )
    )
    # How the currency was found, for example "The items are priced with the ₱ symbol"
    currency_inference_reason: str = Field(
        description="One short sentence saying which clue showed the currency, or that none did"
    )
    items: list[StructuredReceiptItem]

    @field_validator("transaction_date")
    @classmethod
    def _check_plausible_date(cls, value: date) -> date:
        # Catch misread dates such as 0101-01-15 (from 01/15/2025); one extra day
        # allows for receipts printed in a time zone ahead of the server's
        if value.year < MIN_RECEIPT_YEAR or value > date.today() + timedelta(days=1):
            raise ValueError(f"Implausible transaction date: {value.isoformat()}")
        return value


class StructuredReceiptResult(StructuredReceipt):
    """The structured receipt returned to the review screen: the receipt fields plus the
    category the AI picked and why. Not sent to the LLM, and not stored with the receipt.
    """

    # None when no category could be chosen, for example when the user has no expense
    # categories; the user then picks one while reviewing
    category_id: uuid.UUID | None = None
    category_name: str | None = None
    category_inference_reason: str | None = None


class ReceiptResetResponse(BaseModel):
    deleted_receipts: int
    deleted_files: int


class ReceiptStructureResponse(BaseModel):
    id: uuid.UUID
    status: str
    # None when structuring failed; error then holds the reason
    data: StructuredReceiptResult | None = None
    error: str | None = None
