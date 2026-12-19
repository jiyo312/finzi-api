import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from finzi_api.core.errors import AppError, ConflictError

from .interfaces import ICurrencyRepository
from .models import Currency
from .schemas import CurrencyResponse


def _to_response(row: Currency) -> CurrencyResponse:
    return CurrencyResponse(
        id=row.id,
        currency_code=row.currency_code,
        currency_name=row.currency_name,
        currency_symbol=row.currency_symbol,
    )


class PostgresCurrencyRepository(ICurrencyRepository):
    """Stores currencies in the Postgres ``currencies`` table."""

    def __init__(self, session: Session):
        self._session = session

    def list_all(self) -> list[CurrencyResponse]:
        try:
            rows = self._session.scalars(
                select(Currency).order_by(Currency.currency_code)
            ).all()
        except SQLAlchemyError as exc:
            raise AppError("Failed to read currencies") from exc
        return [_to_response(row) for row in rows]

    def get(self, currency_id: uuid.UUID) -> CurrencyResponse | None:
        try:
            row = self._session.get(Currency, currency_id)
        except SQLAlchemyError as exc:
            raise AppError("Failed to read currency") from exc
        return _to_response(row) if row else None

    def get_by_code(self, currency_code: str) -> CurrencyResponse | None:
        try:
            row = self._session.scalar(
                select(Currency).where(Currency.currency_code == currency_code)
            )
        except SQLAlchemyError as exc:
            raise AppError("Failed to read currency") from exc
        return _to_response(row) if row else None

    def create(self, currency: CurrencyResponse) -> None:
        row = Currency(
            id=currency.id,
            currency_code=currency.currency_code,
            currency_name=currency.currency_name,
            currency_symbol=currency.currency_symbol,
        )
        try:
            self._session.add(row)
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                f"Currency {currency.currency_code} already exists"
            ) from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to save currency") from exc

    def update(self, currency: CurrencyResponse) -> None:
        try:
            row = self._session.get(Currency, currency.id)
            if row is None:
                raise AppError("Currency record disappeared during the update")
            row.currency_code = currency.currency_code
            row.currency_name = currency.currency_name
            row.currency_symbol = currency.currency_symbol
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                f"Currency {currency.currency_code} already exists"
            ) from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to save currency") from exc

    def delete(self, currency_id: uuid.UUID) -> None:
        try:
            row = self._session.get(Currency, currency_id)
            if row is None:
                return
            self._session.delete(row)
            self._session.commit()
        except IntegrityError as exc:
            # The foreign key from transactions.currency_id blocks the delete
            self._session.rollback()
            raise ConflictError(
                "Currency is in use by transactions or a user's default and can't be deleted"
            ) from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to delete currency") from exc
