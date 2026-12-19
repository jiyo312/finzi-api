import uuid

from finzi_api.core.errors import AppError, NotFoundError

from .interfaces import ICurrencyRepository
from .schemas import CurrencyCreate, CurrencyResponse, CurrencyUpdate


class CurrencyService:
    def __init__(self, currency_repository: ICurrencyRepository):
        self._currency_repository = currency_repository

    def list_all(self) -> list[CurrencyResponse]:
        return self._currency_repository.list_all()

    def get(self, currency_id: uuid.UUID) -> CurrencyResponse:
        currency = self._currency_repository.get(currency_id)
        if currency is None:
            raise NotFoundError("Currency not found")
        return currency

    def get_by_code(self, currency_code: str) -> CurrencyResponse:
        currency = self._currency_repository.get_by_code(currency_code.upper())
        if currency is None:
            raise NotFoundError(f"Currency {currency_code.upper()} not found")
        return currency

    def default_currency(self, code: str) -> CurrencyResponse:
        # The user's default currency, used when a receipt shows no currency clue
        currency = self._currency_repository.get_by_code(code.upper())
        if currency is None:
            raise AppError(
                f"The default currency {code} is not in the currencies table"
            )
        return currency

    def create(self, data: CurrencyCreate) -> CurrencyResponse:
        currency = CurrencyResponse(
            id=uuid.uuid4(),
            currency_code=data.currency_code,
            currency_name=data.currency_name,
            currency_symbol=data.currency_symbol,
        )
        self._currency_repository.create(currency)
        return currency

    def update(self, currency_id: uuid.UUID, data: CurrencyUpdate) -> CurrencyResponse:
        # 404 if the currency doesn't exist
        self.get(currency_id)
        currency = CurrencyResponse(
            id=currency_id,
            currency_code=data.currency_code,
            currency_name=data.currency_name,
            currency_symbol=data.currency_symbol,
        )
        self._currency_repository.update(currency)
        return currency

    def delete(self, currency_id: uuid.UUID) -> None:
        # 404 if the currency doesn't exist
        self.get(currency_id)
        self._currency_repository.delete(currency_id)
