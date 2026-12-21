import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, cast, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from finzi_api.core.errors import AppError
from finzi_api.features.categories.models import Category
from finzi_api.features.currencies.models import Currency
from finzi_api.features.transactions.models import Transaction

from .interfaces import IAnalyticsRepository
from .schemas import CategoryTotal


class PostgresAnalyticsRepository(IAnalyticsRepository):
    """Sums transactions in Postgres. Read-only: it never changes the transaction tables."""

    def __init__(self, session: Session):
        self._session = session

    def totals_by_category(
        self, user_id: uuid.UUID, start: date, end: date
    ) -> list[tuple[str, str, CategoryTotal]]:
        # One row per currency and category, summed in the database
        total = func.sum(Transaction.total_amount)
        statement = (
            select(
                Currency.currency_code,
                Currency.currency_symbol,
                Category.id,
                Category.name,
                Category.type,
                total,
            )
            .join(Category, Category.id == Transaction.category_id)
            .join(Currency, Currency.id == Transaction.currency_id)
            .where(
                Transaction.user_id == user_id,
                Transaction.transaction_date >= start,
                Transaction.transaction_date < end,
            )
            .group_by(
                Currency.currency_code,
                Currency.currency_symbol,
                Category.id,
                Category.name,
                Category.type,
            )
            .order_by(Currency.currency_code, total.desc())
        )
        try:
            rows = self._session.execute(statement).all()
        except SQLAlchemyError as exc:
            raise AppError("Failed to read transaction totals") from exc
        return [
            (
                code,
                symbol,
                CategoryTotal(
                    category_id=category_id,
                    category_name=name,
                    category_type=category_type,
                    total=amount,
                ),
            )
            for code, symbol, category_id, name, category_type, amount in rows
        ]

    def monthly_expense_totals(
        self, user_id: uuid.UUID, start: date, end: date
    ) -> list[tuple[date, str, str, Decimal, int]]:
        # One row per month and currency, summed and counted in the database.
        # date_trunc returns a timestamp, so it is cast back to the month's first day.
        month = cast(func.date_trunc("month", Transaction.transaction_date), Date)
        statement = (
            select(
                month,
                Currency.currency_code,
                Currency.currency_symbol,
                func.sum(Transaction.total_amount),
                func.count(),
            )
            .join(Category, Category.id == Transaction.category_id)
            .join(Currency, Currency.id == Transaction.currency_id)
            .where(
                Transaction.user_id == user_id,
                Transaction.transaction_date >= start,
                Transaction.transaction_date < end,
                Category.type == "expense",
            )
            .group_by(month, Currency.currency_code, Currency.currency_symbol)
            .order_by(Currency.currency_code, month)
        )
        try:
            rows = self._session.execute(statement).all()
        except SQLAlchemyError as exc:
            raise AppError("Failed to read monthly expense totals") from exc
        return [
            (month_start, code, symbol, total, count)
            for month_start, code, symbol, total, count in rows
        ]
