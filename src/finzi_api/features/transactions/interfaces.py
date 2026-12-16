import uuid
from abc import ABC, abstractmethod

from .schemas import TransactionResponse


class ITransactionRepository(ABC):
    """Contract for persisting transactions and their items."""

    @abstractmethod
    def create(self, transaction: TransactionResponse, user_id: str | None) -> None:
        """Insert a transaction together with its items, in one commit.

        Args:
            transaction: The transaction to store. Its ``category_id``,
                ``total_amount`` and each item's ``amount`` are already set.
            user_id: Id of the user who owns the transaction, a UUID string.

        Raises:
            BadRequestError: If the receipt or a category does not exist.
            AppError: If the transaction could not be saved.
        """

    @abstractmethod
    def receipt_belongs_to(self, user_id: uuid.UUID, receipt_id: uuid.UUID) -> bool:
        """Say whether the receipt exists and belongs to the user.

        Raises:
            AppError: If the receipt could not be read.
        """

    @abstractmethod
    def list_all(
        self, user_id: uuid.UUID, limit: int, offset: int
    ) -> list[TransactionResponse]:
        """Read the user's transactions with their items, newest first.

        Args:
            user_id: Id of the user whose transactions are read.
            limit: Maximum number of transactions to return.
            offset: Number of transactions to skip, for paging.

        Returns:
            The transactions, each with its items and category name.
            Empty if there are none in that range.

        Raises:
            AppError: If the transactions could not be read.
        """

