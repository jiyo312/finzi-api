import logging
import uuid
from collections.abc import Callable

from finzi_api.core.errors import AppError, UnauthorizedError

from .implementation import IdentityAlreadyExistsError
from .interfaces import IUserRepository
from .schemas import UserResponse, UserUpdate


logger = logging.getLogger(__name__)


class UserService:
    def __init__(
        self,
        user_repository: IUserRepository,
        delete_files: Callable[[str], int] | None = None,
    ):
        self._user_repository = user_repository
        # Deletes every stored file whose key starts with the given prefix
        self._delete_files = delete_files

    def find_or_create_by_identity(
        self,
        issuer: str,
        provider: str,
        provider_user_id: str,
        email: str | None,
        name: str | None,
    ) -> UserResponse:
        """Return the user linked to an external identity, creating it on first login."""
        user = self._user_repository.find_by_identity(issuer, provider_user_id)
        if user:
            return user

        try:
            return self._user_repository.create_with_identity(
                email=email,
                name=name,
                issuer=issuer,
                provider=provider,
                provider_user_id=provider_user_id,
            )
        except IdentityAlreadyExistsError:
            # Two first-time logins ran at once and the other one created the user
            user = self._user_repository.find_by_identity(issuer, provider_user_id)
            if user is None:
                raise AppError("Failed to create user")
            return user

    def get(self, user_id: uuid.UUID) -> UserResponse:
        """Return the user, or raise UnauthorizedError if the session's user is gone."""
        user = self._user_repository.find_by_id(user_id)
        if user is None:
            raise UnauthorizedError()
        return user

    def update(self, user_id: uuid.UUID, data: UserUpdate) -> UserResponse:
        """Change the user's default currency (400 if it isn't in the currencies table)."""
        user = self._user_repository.update_default_currency(
            user_id, data.default_currency.upper()
        )
        if user is None:
            raise UnauthorizedError()
        return user


    def delete_account(self, user_id: uuid.UUID) -> None:
        """Delete the user, all their data and their receipt files (users/<user_id>/).

        The database rows are deleted first, in one transaction. Removing the files comes
        after; if it fails, the account is still gone and the failure is only logged.
        """
        receipt_ids = self._user_repository.delete_with_data(user_id)
        if receipt_ids is None:
            raise UnauthorizedError()
        if self._delete_files is None:
            return
        # Files are stored under users/<user_id>/. Receipts uploaded under older layouts are
        # under receipts/<user_id>/ or receipts/<receipt_id>/, so those are removed as well.
        prefixes = [
            f"users/{user_id}/",
            f"receipts/{user_id}/",
            *(f"receipts/{rid}/" for rid in receipt_ids),
        ]
        for prefix in prefixes:
            try:
                self._delete_files(prefix)
            except Exception:
                logger.exception("Could not delete the files under %s", prefix)
