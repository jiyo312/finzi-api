import uuid

from finzi_api.core.errors import AppError, UnauthorizedError

from .implementation import IdentityAlreadyExistsError
from .interfaces import IUserRepository
from .schemas import UserResponse, UserUpdate


class UserService:
    def __init__(self, user_repository: IUserRepository):
        self._user_repository = user_repository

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
