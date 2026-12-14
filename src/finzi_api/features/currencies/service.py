import uuid

from finzi_api.core.errors import AppError, NotFoundError

from .interfaces import ICurrencyRepository
from .schemas import CurrencyCreate, CurrencyResponse, CurrencyUpdate


class CurrencyService:
    def __init__(self, currency_repository: ICurrencyRepository, default_currency_code: str):
        # The default code comes from the DEFAULT_CURRENCY setting
        self._currency_repository = currency_repository
        self._default_currency_code = default_currency_code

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

    def default_currency(self, preferred_code: str | None = None) -> CurrencyResponse:
        # Used when a receipt shows no currency clue. The user's own default comes first;
        # a code that isn't in the table is ignored, and the DEFAULT_CURRENCY setting is used.
        for code in (preferred_code, self._default_currency_code):
            if not code:
                continue
            currency = self._currency_repository.get_by_code(code.upper())
            if currency is not None:
                return currency
        raise AppError(
            f"The default currency {self._default_currency_code} is not in the currencies table"
        )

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
