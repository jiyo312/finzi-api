import uuid
from decimal import Decimal

from pydantic import BaseModel

from finzi_api.features.categories.schemas import CategoryType


class CategoryTotal(BaseModel):
    """What the user spent, earned or saved in one category during the month."""

    category_id: uuid.UUID
    category_name: str
    category_type: CategoryType
    total: Decimal


class CurrencySummary(BaseModel):
    """One month's totals in one currency. Currencies are never added together."""

    currency_code: str
    currency_symbol: str
    income: Decimal
    expenses: Decimal
    savings: Decimal
    # income - expenses - savings
    balance: Decimal
    categories: list[CategoryTotal]


class MonthlySummary(BaseModel):
    year: int
    month: int
    # One entry per currency the user has transactions in that month; empty if none
    currencies: list[CurrencySummary]
