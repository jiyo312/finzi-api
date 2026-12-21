import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .interfaces import IAnalyticsRepository
from .schemas import (
    CategoryChange,
    CategoryTotal,
    CurrencyExpenses,
    CurrencyFinancialSummary,
    CurrencyMonthlyExpenses,
    CurrencySpendingComparison,
    ExpenseBreakdown,
    ExpenseCategory,
    FinancialSummary,
    MonthExpenses,
    MonthlyExpenses,
    SpendingComparison,
)

# The most months get_monthly_expenses covers in one call
MAX_MONTHS = 12

ZERO = Decimal("0.00")


class AnalyticsService:
    """Totals of a user's transactions. Every month argument is "YYYY-MM", for example
    "2026-12". Amounts in different currencies are never added together."""

    def __init__(self, analytics_repository: IAnalyticsRepository):
        self._analytics_repository = analytics_repository

    def get_financial_summary(self, user_id: uuid.UUID, month: str) -> FinancialSummary:
        """The user's income, expenses, balance and savings rate for one month.

        Returns:
            One entry per currency with transactions that month.

        Raises:
            ValueError: If month is not a valid "YYYY-MM" month.
            AppError: If the transactions could not be read.
        """
        start, end = _month_range(_parse_month(month))
        rows = self._analytics_repository.totals_by_category(user_id, start, end)

        # Sum each currency's income, expenses and savings
        sums: dict[str, tuple[str, dict[str, Decimal]]] = {}
        for code, symbol, total in rows:
            by_type = sums.setdefault(
                code, (symbol, {"income": ZERO, "expense": ZERO, "savings": ZERO})
            )[1]
            by_type[total.category_type] += total.total

        currencies = []
        for code, (symbol, by_type) in sums.items():
            income, expenses = by_type["income"], by_type["expense"]
            currencies.append(
                CurrencyFinancialSummary(
                    currency_code=code,
                    currency_symbol=symbol,
                    total_income=income,
                    total_expenses=expenses,
                    balance=income - expenses - by_type["savings"],
                    savings_rate=_percent(income - expenses, income),
                )
            )
        return FinancialSummary(month=month, currencies=currencies)

    def get_monthly_expenses(
        self, user_id: uuid.UUID, from_month: str, to_month: str
    ) -> MonthlyExpenses:
        """The user's total expenses and number of expense transactions per month.

        Args:
            user_id: Id of the user whose expenses are summed.
            from_month: First month of the range, included.
            to_month: Last month of the range, included.

        Returns:
            One entry per currency with expenses in the range, listing every month of
            the range in order. Months without expenses have a total and count of 0.

        Raises:
            ValueError: If a month is not a valid "YYYY-MM" month, to_month is before
                from_month, or the range is longer than 12 months.
            AppError: If the transactions could not be read.
        """
        first, last = _parse_month(from_month), _parse_month(to_month)
        months = _months_between(first, last)
        if not months:
            raise ValueError("to_month must not be before from_month")
        if len(months) > MAX_MONTHS:
            raise ValueError(f"The range can be at most {MAX_MONTHS} months long")
        start, _ = _month_range(first)
        _, end = _month_range(last)
        rows = self._analytics_repository.monthly_expense_totals(user_id, start, end)

        # Fill in each currency's months, so months without expenses show as 0
        by_currency: dict[str, tuple[str, dict[str, tuple[Decimal, int]]]] = {}
        for month_start, code, symbol, total, count in rows:
            by_currency.setdefault(code, (symbol, {}))[1][_label(month_start)] = (
                total,
                count,
            )

        return MonthlyExpenses(
            from_month=from_month,
            to_month=to_month,
            currencies=[
                CurrencyMonthlyExpenses(
                    currency_code=code,
                    currency_symbol=symbol,
                    months=[
                        MonthExpenses(
                            month=label,
                            total_expenses=totals.get(label, (ZERO, 0))[0],
                            transaction_count=totals.get(label, (ZERO, 0))[1],
                        )
                        for label in months
                    ],
                )
                for code, (symbol, totals) in by_currency.items()
            ],
        )

    def get_expenses_by_category(
        self, user_id: uuid.UUID, month: str
    ) -> ExpenseBreakdown:
        """What the user spent per expense category in one month.

        Returns:
            One entry per currency with expenses that month, each with its total and its
            categories, largest first. Income and savings categories are left out.

        Raises:
            ValueError: If month is not a valid "YYYY-MM" month.
            AppError: If the transactions could not be read.
        """
        start, end = _month_range(_parse_month(month))
        rows = self._analytics_repository.totals_by_category(user_id, start, end)

        currencies = []
        # The rows arrive largest first within each currency, so the categories keep
        # that order
        for code, (symbol, categories) in _expenses_by_currency(rows).items():
            currency_total = sum((c.total for c in categories), ZERO)
            currencies.append(
                CurrencyExpenses(
                    currency_code=code,
                    currency_symbol=symbol,
                    total=currency_total,
                    categories=[
                        ExpenseCategory(
                            category_id=c.category_id,
                            category_name=c.category_name,
                            total=c.total,
                            share=_percent(c.total, currency_total) or Decimal("0.0"),
                        )
                        for c in categories
                    ],
                )
            )
        return ExpenseBreakdown(month=month, currencies=currencies)

    def compare_monthly_spending(
        self, user_id: uuid.UUID, from_month: str, to_month: str
    ) -> SpendingComparison:
        """How the user's spending changed from one month to another.

        Args:
            user_id: Id of the user whose expenses are compared.
            from_month: The month to compare from, usually the earlier one.
            to_month: The month to compare to.

        Returns:
            One entry per currency with expenses in either month: both totals, the
            change and the change in percent, and every category's change, largest
            change first. Income and savings categories are left out.

        Raises:
            ValueError: If a month is not a valid "YYYY-MM" month.
            AppError: If the transactions could not be read.
        """
        before = _expenses_by_currency(
            self._analytics_repository.totals_by_category(
                user_id, *_month_range(_parse_month(from_month))
            )
        )
        after = _expenses_by_currency(
            self._analytics_repository.totals_by_category(
                user_id, *_month_range(_parse_month(to_month))
            )
        )

        currencies = []
        for code in sorted(before.keys() | after.keys()):
            symbol = (before.get(code) or after[code])[0]
            from_categories = {c.category_id: c for c in before.get(code, ("", []))[1]}
            to_categories = {c.category_id: c for c in after.get(code, ("", []))[1]}

            categories = []
            for category_id in from_categories.keys() | to_categories.keys():
                old, new = from_categories.get(category_id), to_categories.get(
                    category_id
                )
                from_total = old.total if old else ZERO
                to_total = new.total if new else ZERO
                categories.append(
                    CategoryChange(
                        category_id=category_id,
                        category_name=(new or old).category_name,
                        from_total=from_total,
                        to_total=to_total,
                        change=to_total - from_total,
                    )
                )
            categories.sort(key=lambda c: (-abs(c.change), c.category_name))

            from_total = sum((c.from_total for c in categories), ZERO)
            to_total = sum((c.to_total for c in categories), ZERO)
            currencies.append(
                CurrencySpendingComparison(
                    currency_code=code,
                    currency_symbol=symbol,
                    from_total=from_total,
                    to_total=to_total,
                    change=to_total - from_total,
                    change_percent=_percent(to_total - from_total, from_total),
                    categories=categories,
                )
            )
        return SpendingComparison(
            from_month=from_month, to_month=to_month, currencies=currencies
        )


def _parse_month(month: str) -> tuple[int, int]:
    """The year and month of a "YYYY-MM" string, such as "2026-12".

    Raises:
        ValueError: If the string is not a valid "YYYY-MM" month.
    """
    parts = month.split("-")
    if len(parts) != 2 or len(parts[0]) != 4 or len(parts[1]) != 2:
        raise ValueError(f'Expected a month like "2026-12", got {month!r}')
    year, month_number = int(parts[0]), int(parts[1])
    if not 1 <= month_number <= 12:
        raise ValueError(f'Expected a month like "2026-12", got {month!r}')
    return year, month_number


def _month_range(year_month: tuple[int, int]) -> tuple[date, date]:
    """The first day of the month and the first day of the next one."""
    year, month = year_month
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return start, end


def _months_between(first: tuple[int, int], last: tuple[int, int]) -> list[str]:
    """Every month from first to last, both included, as "YYYY-MM". Empty when last is
    before first."""
    start = first[0] * 12 + first[1] - 1
    stop = last[0] * 12 + last[1] - 1
    return [
        f"{index // 12:04d}-{index % 12 + 1:02d}" for index in range(start, stop + 1)
    ]


def _label(day: date) -> str:
    """The "YYYY-MM" month of a date."""
    return f"{day.year:04d}-{day.month:02d}"


def _expenses_by_currency(
    rows: list[tuple[str, str, CategoryTotal]],
) -> dict[str, tuple[str, list[CategoryTotal]]]:
    """The expense categories of each currency, keeping the rows' order. Income and
    savings categories are left out."""
    by_currency: dict[str, tuple[str, list[CategoryTotal]]] = {}
    for code, symbol, total in rows:
        if total.category_type == "expense":
            by_currency.setdefault(code, (symbol, []))[1].append(total)
    return by_currency


def _percent(part: Decimal, whole: Decimal) -> Decimal | None:
    """part as a percentage of whole, with one decimal. None when whole is 0."""
    if whole == 0:
        return None
    return (part / whole * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
