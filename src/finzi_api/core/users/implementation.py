import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from finzi_api.core.errors import AppError

from .interfaces import IUserRepository
from .models import User, UserIdentity
from .schemas import UserResponse


class IdentityAlreadyExistsError(AppError):
    """Another request linked the same (issuer, provider_user_id) first."""

    status_code = 409
    message = "Identity already exists"


def _to_response(user: User) -> UserResponse:
    return UserResponse(id=user.id, email=user.email, name=user.name)


class PostgresUserRepository(IUserRepository):
    """Reads and writes the Postgres ``users`` and ``user_identities`` tables."""

    def __init__(self, session: Session):
        self._session = session

    def find_by_identity(self, issuer: str, provider_user_id: str) -> UserResponse | None:
        statement = (
            select(User)
            .join(UserIdentity, UserIdentity.user_id == User.id)
            .where(
                UserIdentity.issuer == issuer,
                UserIdentity.provider_user_id == provider_user_id,
            )
        )
        try:
            user = self._session.scalars(statement).one_or_none()
        except SQLAlchemyError as exc:
            raise AppError("Failed to read user") from exc
        return _to_response(user) if user else None

    def create_with_identity(
        self,
        email: str | None,
        name: str | None,
        issuer: str,
        provider: str,
        provider_user_id: str,
    ) -> UserResponse:
        user = User(id=uuid.uuid4(), email=email, name=name)
        identity = UserIdentity(
            id=uuid.uuid4(),
            user=user,
            issuer=issuer,
            provider=provider,
            provider_user_id=provider_user_id,
        )
        # Both rows are committed together, so a user never exists without an identity
        try:
            self._session.add_all([user, identity])
            self._session.commit()
        except IntegrityError as exc:
            # The unique (issuer, provider_user_id) constraint failed: a parallel login won
            self._session.rollback()
            raise IdentityAlreadyExistsError() from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to create user") from exc
        return _to_response(user)
