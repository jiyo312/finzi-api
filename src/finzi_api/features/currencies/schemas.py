import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CurrencyBase(BaseModel):
    # Strip spaces first, so a symbol of only spaces fails the length check
    model_config = ConfigDict(str_strip_whitespace=True)

    # ISO 4217 code such as PHP; stored in upper case
    currency_code: str = Field(min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    # The English name, such as Philippine Peso
    currency_name: str = Field(min_length=1, max_length=100)
    # The symbol shown next to amounts, such as ₱
    currency_symbol: str = Field(min_length=1, max_length=8)

    @field_validator("currency_code")
    @classmethod
    def _upper_case(cls, value: str) -> str:
        return value.upper()


class CurrencyCreate(CurrencyBase):
    pass


class CurrencyUpdate(CurrencyBase):
    pass


class CurrencyResponse(BaseModel):
    id: uuid.UUID
    currency_code: str
    currency_name: str
    currency_symbol: str
