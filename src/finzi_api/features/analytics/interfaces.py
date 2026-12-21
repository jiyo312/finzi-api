import uuid
from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal

from .schemas import CategoryTotal


class IAnalyticsRepository(ABC):
    """Contract for reading totals of a user's transactions."""

    @abstractmethod
    def totals_by_category(
        self, user_id: uuid.UUID, start: date, end: date
    ) -> list[tuple[str, str, CategoryTotal]]:
        """Sum the user's transactions per currency and category in a date range.

        Args:
            user_id: Id of the user whose transactions are summed.
            start: First day of the range, included.
            end: Day after the range, excluded.

        Returns:
            ``(currency_code, currency_symbol, category total)`` for every currency and
            category that has transactions in the range, largest total first within each
            currency.

        Raises:
            AppError: If the transactions could not be read.
        """

    @abstractmethod
    def monthly_expense_totals(
        self, user_id: uuid.UUID, start: date, end: date
    ) -> list[tuple[date, str, str, Decimal, int]]:
        """Sum and count the user's expense transactions per month and currency.

        Args:
            user_id: Id of the user whose transactions are summed.
            start: First day of the range, included.
            end: Day after the range, excluded.

        Returns:
            ``(first day of the month, currency_code, currency_symbol, total, count)``
            for every month and currency that has expense transactions in the range.
            Months without expenses are left out.

        Raises:
            AppError: If the transactions could not be read.
        """
