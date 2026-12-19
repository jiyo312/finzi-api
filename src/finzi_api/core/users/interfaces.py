import uuid
from abc import ABC, abstractmethod

from .schemas import UserResponse


class IUserRepository(ABC):
    """Contract for reading and creating users and their external identities."""

    @abstractmethod
    def find_by_identity(
        self, issuer: str, provider_user_id: str
    ) -> UserResponse | None:
        """Find the user linked to an external identity.

        Args:
            issuer: The token's ``iss`` claim, for example ``"https://accounts.google.com"``.
            provider_user_id: The token's ``sub`` claim.

        Returns:
            The linked user, or ``None`` if this identity has never logged in.

        Raises:
            AppError: If the user could not be read.
        """

    @abstractmethod
    def find_by_id(self, user_id: uuid.UUID) -> UserResponse | None:
        """Find a user by id.

        Returns:
            The user, or ``None`` if there is none with this id.

        Raises:
            AppError: If the user could not be read.
        """

    @abstractmethod
    def create_with_identity(
        self,
        email: str | None,
        name: str | None,
        issuer: str,
        provider: str,
        provider_user_id: str,
    ) -> UserResponse:
        """Create a user and link an external identity to it, in one transaction.

        Returns:
            The new user.

        Raises:
            IdentityAlreadyExistsError: If another request linked this identity first.
            AppError: If the user could not be created.
        """

    @abstractmethod
    def update_default_currency(
        self, user_id: uuid.UUID, currency_code: str
    ) -> UserResponse | None:
        """Set a user's default currency.

        Returns:
            The updated user, or ``None`` if there is no user with this id.

        Raises:
            BadRequestError: If ``currency_code`` is not in the currencies table.
            AppError: If the user could not be updated.
        """

    @abstractmethod
    def delete_with_data(self, user_id: uuid.UUID) -> list[uuid.UUID] | None:
        """Delete a user and everything that belongs to them, in one transaction.

        Removes the user's transactions (and their items) and receipts, then the user. The
        database cascades the user's categories, identities and sessions.

        Returns:
            The ids of the deleted receipts, so their files can be removed from storage, or
            ``None`` if there is no user with this id.

        Raises:
            AppError: If the data could not be deleted. Nothing is deleted then.
        """
