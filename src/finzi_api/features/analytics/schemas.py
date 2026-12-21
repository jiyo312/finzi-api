import uuid
from decimal import Decimal

from pydantic import BaseModel

from finzi_api.features.categories.schemas import CategoryType

# Every month in these results is a "YYYY-MM" string, for example "2026-12". Amounts in
# different currencies are never added together, so each result is split per currency.


class CategoryTotal(BaseModel):
    """What the user spent, earned or saved in one category during a date range."""

    category_id: uuid.UUID
    category_name: str
    category_type: CategoryType
    total: Decimal


# get_financial_summary


class CurrencyFinancialSummary(BaseModel):
    """One month's income and expenses in one currency."""

    currency_code: str
    currency_symbol: str
    total_income: Decimal
    total_expenses: Decimal
    # income - expenses - money moved to savings
    balance: Decimal
    # The part of income that wasn't spent, (income - expenses) / income, in percent
    # with one decimal. None when there was no income, since it can't be computed.
    savings_rate: Decimal | None


class FinancialSummary(BaseModel):
    month: str
    # One entry per currency the user has transactions in that month; empty if none
    currencies: list[CurrencyFinancialSummary]


# get_monthly_expenses


class MonthExpenses(BaseModel):
    """One month's expenses in one currency."""

    month: str
    total_expenses: Decimal
    transaction_count: int


class CurrencyMonthlyExpenses(BaseModel):
    currency_code: str
    currency_symbol: str
    # Every month of the range in order, including months with no expenses
    months: list[MonthExpenses]


class MonthlyExpenses(BaseModel):
    from_month: str
    to_month: str
    # One entry per currency the user has expenses in during the range; empty if none
    currencies: list[CurrencyMonthlyExpenses]


# get_expenses_by_category


class ExpenseCategory(BaseModel):
    """What the user spent in one expense category during the month."""

    category_id: uuid.UUID
    category_name: str
    total: Decimal
    # This category's part of the currency's expenses, in percent with one decimal
    share: Decimal


class CurrencyExpenses(BaseModel):
    """One month's expenses in one currency."""

    currency_code: str
    currency_symbol: str
    total: Decimal
    # Largest first
    categories: list[ExpenseCategory]


class ExpenseBreakdown(BaseModel):
    month: str
    # One entry per currency the user has expenses in that month; empty if none
    currencies: list[CurrencyExpenses]


# compare_monthly_spending


class CategoryChange(BaseModel):
    """How spending in one expense category changed between the two months."""

    category_id: uuid.UUID
    category_name: str
    # 0 when the category had no spending that month
    from_total: Decimal
    to_total: Decimal
    # to_total - from_total; positive means more was spent
    change: Decimal


class CurrencySpendingComparison(BaseModel):
    currency_code: str
    currency_symbol: str
    from_total: Decimal
    to_total: Decimal
    # to_total - from_total; positive means more was spent
    change: Decimal
    # change as a percentage of from_total, with one decimal. None when from_total is
    # 0, since it can't be computed.
    change_percent: Decimal | None
    # Every category with spending in either month, largest change first
    categories: list[CategoryChange]


class SpendingComparison(BaseModel):
    from_month: str
    to_month: str
    # One entry per currency the user has expenses in during either month; empty if none
    currencies: list[CurrencySpendingComparison]
