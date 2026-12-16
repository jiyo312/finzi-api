import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field

from finzi_api.features.categories.schemas import CategoryType


class TransactionItemCreate(BaseModel):
    item_name: str = Field(min_length=1, max_length=255)
    # Optional: receipts don't always print a quantity, so a missing one is saved as 1
    quantity: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=3)
    # The reviewed line total; the source of truth, stored as sent
    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    category_id: uuid.UUID | None = None


class TransactionCreate(BaseModel):
    # The receipt the transaction was read from, or None for one entered by hand
    receipt_id: uuid.UUID | None = None
    # One of the user's categories. When it's missing, the LLM chooses one of the user's
    # expense categories from the merchant and items.
    category_id: uuid.UUID | None = None
    # The currency of every amount, from the currencies table. The user can change the one
    # the receipt suggested, so this is what the user confirmed.
    currency_id: uuid.UUID
    # How the currency was detected, or that the user chose it
    currency_inference_reason: str = Field(min_length=1, max_length=500)
    merchant: str = Field(min_length=1, max_length=255)
    transaction_date: date
    items: list[TransactionItemCreate] = Field(min_length=1)


class TransactionItemResponse(BaseModel):
    id: uuid.UUID
    item_name: str
    quantity: Decimal
    unit_price: Decimal
    amount: Decimal
    category_id: uuid.UUID | None


class TransactionResponse(BaseModel):
    id: uuid.UUID
    # None for a transaction entered by hand
    receipt_id: uuid.UUID | None
    category_id: uuid.UUID
    # For display; not stored on the transaction (they live in categories)
    category_name: str
    category_type: CategoryType
    currency_id: uuid.UUID
    # For display; not stored on the transaction (they live in currencies)
    currency_code: str
    currency_symbol: str
    currency_inference_reason: str
    merchant: str
    transaction_date: date
    total_amount: Decimal
    items: list[TransactionItemResponse]

