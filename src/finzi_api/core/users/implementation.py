import uuid

from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from finzi_api.core.errors import AppError, BadRequestError

from .interfaces import IUserRepository
from .models import User, UserIdentity
from .schemas import UserResponse


class IdentityAlreadyExistsError(AppError):
    """Another request linked the same (issuer, provider_user_id) first."""

    status_code = 409
    message = "Identity already exists"


# Gives a new user their own copy of the default_categories rows, which they can then
# edit or delete. Plain SQL, so the users module doesn't depend on the categories feature.
_COPY_DEFAULT_CATEGORIES = text(
    "INSERT INTO categories (id, user_id, name, type, description) "
    "SELECT gen_random_uuid(), :user_id, name, type, description FROM default_categories"
)


_USER_RECEIPT_IDS = text("SELECT id FROM receipts WHERE user_id = :user_id")
_DELETE_USER_TRANSACTIONS = text("DELETE FROM transactions WHERE user_id = :user_id")
_DELETE_USER_RECEIPTS = text("DELETE FROM receipts WHERE user_id = :user_id")


def _to_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        default_currency=user.default_currency,
    )


class PostgresUserRepository(IUserRepository):
    """Reads and writes the Postgres ``users`` and ``user_identities`` tables."""

    def __init__(self, session: Session):
        self._session = session

    def find_by_identity(
        self, issuer: str, provider_user_id: str
    ) -> UserResponse | None:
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

    def find_by_id(self, user_id: uuid.UUID) -> UserResponse | None:
        try:
            user = self._session.get(User, user_id)
        except SQLAlchemyError as exc:
            raise AppError("Failed to read user") from exc
        return _to_response(user) if user else None

    def update_default_currency(
        self, user_id: uuid.UUID, currency_code: str
    ) -> UserResponse | None:
        try:
            user = self._session.get(User, user_id)
            if user is None:
                return None
            user.default_currency = currency_code
            self._session.commit()
        except IntegrityError as exc:
            # The foreign key to the currencies table failed
            self._session.rollback()
            raise BadRequestError(f"Currency {currency_code} is not available") from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to update user") from exc
        return _to_response(user)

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
        # The user, the identity and the user's starting categories are committed together,
        # so a user never exists without an identity or categories
        try:
            self._session.add_all([user, identity])
            self._session.flush()
            self._session.execute(_COPY_DEFAULT_CATEGORIES, {"user_id": user.id})
            self._session.commit()
        except IntegrityError as exc:
            # The unique (issuer, provider_user_id) constraint failed: a parallel login won
            self._session.rollback()
            raise IdentityAlreadyExistsError() from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to create user") from exc
        return _to_response(user)

    def delete_with_data(self, user_id: uuid.UUID) -> list[uuid.UUID] | None:
        try:
            if self._session.get(User, user_id) is None:
                return None
            params = {"user_id": user_id}
            receipt_ids = list(self._session.scalars(_USER_RECEIPT_IDS, params))
            # Transactions first: they point at the user's receipts and categories, and
            # their items are deleted with them. Plain SQL, so the users module doesn't
            # depend on the receipts and transactions features.
            self._session.execute(_DELETE_USER_TRANSACTIONS, params)
            self._session.execute(_DELETE_USER_RECEIPTS, params)
            # Categories, identities and sessions are deleted by the database (ON DELETE CASCADE)
            self._session.execute(delete(User).where(User.id == user_id))
            self._session.commit()
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to delete the account") from exc
        return receipt_ids
