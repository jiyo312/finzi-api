import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class TransactionItemCreate(BaseModel):
    item_name: str = Field(min_length=1, max_length=255)
    # Optional: receipts don't always print a quantity, so a missing one is saved as 1
    quantity: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=3)
    # The reviewed line total; the source of truth, stored as sent
    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    category_id: uuid.UUID | None = None


class TransactionCreate(BaseModel):
    receipt_id: uuid.UUID
    category_id: uuid.UUID | None = None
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
    receipt_id: uuid.UUID
    category_id: uuid.UUID | None
    merchant: str
    transaction_date: date
    total_amount: Decimal
    items: list[TransactionItemResponse]
