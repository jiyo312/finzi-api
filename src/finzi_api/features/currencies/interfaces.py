import uuid
from abc import ABC, abstractmethod

from .schemas import CurrencyResponse


class ICurrencyRepository(ABC):
    """Contract for persisting the currencies a transaction can be in."""

    @abstractmethod
    def list_all(self) -> list[CurrencyResponse]:
        """Read every currency, sorted by code.

        Returns:
            The currencies. Empty if none have been added.

        Raises:
            AppError: If the currencies could not be read.
        """

    @abstractmethod
    def get(self, currency_id: uuid.UUID) -> CurrencyResponse | None:
        """Find a currency by id.

        Args:
            currency_id: Unique id of the currency.

        Returns:
            The currency, or ``None`` if no currency has that id.

        Raises:
            AppError: If the currency could not be read.
        """

    @abstractmethod
    def get_by_code(self, currency_code: str) -> CurrencyResponse | None:
        """Find a currency by its code.

        Args:
            currency_code: Upper case ISO code, for example ``"PHP"``.

        Returns:
            The currency, or ``None`` if no currency has that code.

        Raises:
            AppError: If the currency could not be read.
        """

    @abstractmethod
    def create(self, currency: CurrencyResponse) -> None:
        """Insert a new currency.

        Args:
            currency: The currency to store, with its id already set.

        Raises:
            ConflictError: If another currency already has the same code.
            AppError: If the currency could not be saved.
        """

    @abstractmethod
    def update(self, currency: CurrencyResponse) -> None:
        """Change the code and symbol of an existing currency.

        Args:
            currency: The new values. ``currency.id`` says which currency to change.

        Raises:
            ConflictError: If another currency already has the same code.
            AppError: If the currency could not be saved.
        """

    @abstractmethod
    def delete(self, currency_id: uuid.UUID) -> None:
        """Delete a currency.

        Args:
            currency_id: Unique id of the currency.

        Raises:
            ConflictError: If transactions still use the currency.
            AppError: If the currency could not be deleted.
        """
