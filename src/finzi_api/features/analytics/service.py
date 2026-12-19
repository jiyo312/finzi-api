import uuid
from datetime import date
from decimal import Decimal

from .interfaces import IAnalyticsRepository
from .schemas import CategoryTotal, CurrencySummary, MonthlySummary


class AnalyticsService:
    def __init__(self, analytics_repository: IAnalyticsRepository):
        self._analytics_repository = analytics_repository

    def monthly_summary(
        self, user_id: uuid.UUID, year: int, month: int
    ) -> MonthlySummary:
        start = date(year, month, 1)
        end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
        rows = self._analytics_repository.totals_by_category(user_id, start, end)

        # Group the per-category totals by currency; amounts in different currencies
        # are never added together
        by_currency: dict[str, tuple[str, list[CategoryTotal]]] = {}
        for code, symbol, total in rows:
            by_currency.setdefault(code, (symbol, []))[1].append(total)

        currencies = []
        for code, (symbol, categories) in by_currency.items():
            sums = {
                "income": Decimal("0.00"),
                "expense": Decimal("0.00"),
                "savings": Decimal("0.00"),
            }
            for total in categories:
                sums[total.category_type] += total.total
            currencies.append(
                CurrencySummary(
                    currency_code=code,
                    currency_symbol=symbol,
                    income=sums["income"],
                    expenses=sums["expense"],
                    savings=sums["savings"],
                    balance=sums["income"] - sums["expense"] - sums["savings"],
                    categories=categories,
                )
            )
        return MonthlySummary(year=year, month=month, currencies=currencies)
