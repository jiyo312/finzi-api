import uuid
from abc import ABC, abstractmethod
from datetime import date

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
