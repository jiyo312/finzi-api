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
                ``None`` until users exist.

        Raises:
            BadRequestError: If the receipt or a category does not exist.
            AppError: If the transaction could not be saved.
        """
