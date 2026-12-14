import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from finzi_api.core.errors import AppError, BadRequestError
from finzi_api.features.categories.models import Category
from finzi_api.features.currencies.models import Currency

from .interfaces import ITransactionRepository
from .models import Transaction, TransactionItem
from .schemas import TransactionItemResponse, TransactionResponse


class PostgresTransactionRepository(ITransactionRepository):
    """Stores transactions in the Postgres ``transactions`` and ``transaction_items`` tables."""

    def __init__(self, session: Session):
        self._session = session

    def create(self, transaction: TransactionResponse, user_id: str | None) -> None:
        row = Transaction(
            id=transaction.id,
            user_id=uuid.UUID(user_id) if user_id else None,
            receipt_id=transaction.receipt_id,
            category_id=transaction.category_id,
            currency_id=transaction.currency_id,
            currency_inference_reason=transaction.currency_inference_reason,
            merchant=transaction.merchant,
            transaction_date=transaction.transaction_date,
            total_amount=transaction.total_amount,
            items=[
                TransactionItem(
                    id=item.id,
                    item_name=item.item_name,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    amount=item.amount,
                    category_id=item.category_id,
                )
                for item in transaction.items
            ],
        )
        try:
            # The items are saved with the transaction, in the same commit
            self._session.add(row)
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise BadRequestError("Receipt, category or currency does not exist") from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to save transaction") from exc

    def list_all(self, limit: int, offset: int) -> list[TransactionResponse]:
        # Newest first by transaction date; the id keeps paging stable. The items are
        # loaded with one extra query, and the category name comes from a join.
        statement = (
            select(Transaction, Category.name, Currency.currency_code, Currency.currency_symbol)
            .join(Category, Category.id == Transaction.category_id)
            .join(Currency, Currency.id == Transaction.currency_id)
            .options(selectinload(Transaction.items))
            .order_by(Transaction.transaction_date.desc(), Transaction.id)
            .limit(limit)
            .offset(offset)
        )
        try:
            rows = self._session.execute(statement).all()
        except SQLAlchemyError as exc:
            raise AppError("Failed to read transactions") from exc
        return [
            TransactionResponse(
                id=transaction.id,
                receipt_id=transaction.receipt_id,
                category_id=transaction.category_id,
                category_name=category_name,
                currency_id=transaction.currency_id,
                currency_code=currency_code,
                currency_symbol=currency_symbol,
                currency_inference_reason=transaction.currency_inference_reason,
                merchant=transaction.merchant,
                transaction_date=transaction.transaction_date,
                total_amount=transaction.total_amount,
                items=[
                    TransactionItemResponse(
                        id=item.id,
                        item_name=item.item_name,
                        quantity=item.quantity,
                        unit_price=item.unit_price,
                        amount=item.amount,
                        category_id=item.category_id,
                    )
                    for item in transaction.items
                ],
            )
            for transaction, category_name, currency_code, currency_symbol in rows
        ]
