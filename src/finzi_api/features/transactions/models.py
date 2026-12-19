import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from finzi_api.features.categories.models import (
    Category,
)  # noqa: F401  (registers the categories table for the foreign keys)
from finzi_api.features.currencies.models import (
    Currency,
)  # noqa: F401  (registers the currencies table for the foreign key)
from finzi_api.features.receipts.models import (
    Receipt,
)  # noqa: F401  (registers the receipts table for the foreign key)
from finzi_api.infrastructure.database.base import Base


class Transaction(Base):
    """A row of the ``transactions`` table."""

    __tablename__ = "transactions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    # TODO: make non-nullable once users and authentication exist
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    # None for a transaction entered by hand
    receipt_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("receipts.id"), nullable=True
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("categories.id"), nullable=False
    )
    currency_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("currencies.id"), nullable=False
    )
    currency_inference_reason: Mapped[str] = mapped_column(Text, nullable=False)
    merchant: Mapped[str] = mapped_column(String(255), nullable=False)
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    items: Mapped[list["TransactionItem"]] = relationship(
        back_populates="transaction", cascade="all, delete-orphan"
    )


class TransactionItem(Base):
    """A row of the ``transaction_items`` table."""

    __tablename__ = "transaction_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False
    )
    item_name: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id"))

    transaction: Mapped[Transaction] = relationship(back_populates="items")
