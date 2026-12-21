import uuid
from typing import Annotated

from langchain.tools import BaseTool, tool
from pydantic import Field

from finzi_api.features.analytics.schemas import (
    ExpenseBreakdown,
    FinancialSummary,
    MonthlyExpenses,
    SpendingComparison,
)
from finzi_api.features.analytics.service import AnalyticsService

from .interfaces import IAgent
from .schemas import ChatResponse

SYSTEM_PROMPT = """
You are a helpful financial assistant. 
Assume this current year when the user doesn't explicitly state the year

Always put the full answer in plain text in answer. Add a visual only when it makes
the numbers easier to understand, and set visual to null otherwise:
- pie_chart: parts of a whole, such as spending by category in one month
- bar_chart: one value across several months or categories, such as monthly expenses
- table: comparisons with several numbers per row, such as two months by category
- null: a single number, a short answer, or a reply without numbers

Take every number in a visual from the tool results, never estimate one. Never put
amounts in different currencies in one visual: show the main currency and describe
the others in answer. The answer must make sense without the visual.
"""

# The shape of every month argument. The pattern is part of each tool's argument schema,
# so a month that doesn't match is sent back to the model as a validation error and it
# can retry with a valid one.
MONTH_PATTERN = r"^20[0-9]{2}-(0[1-9]|1[0-2])$"
Month = Annotated[
    str,
    Field(
        pattern=MONTH_PATTERN,
        description='The month as "YYYY-MM", for example "2026-12"',
    ),
]

# Said in every tool description, since it applies to every result
CURRENCY_NOTE = (
    "The result has one entry per currency. Amounts in different currencies are "
    "separate and must not be added together."
)


class AgentService:
    def __init__(self, agent: IAgent, analytics: AnalyticsService):
        self._agent = agent
        self._analytics = analytics

    def chat(self, user_id: uuid.UUID, question: str) -> ChatResponse:
        """Answer the user's question about their money.

        Args:
            user_id: The signed-in user. The tools only read this user's data.
            question: The question as the user typed it.

        Returns:
            The answer as plain text, with an optional table or chart.

        Raises:
            BadGatewayError: If the model could not be reached or gave no answer.
        """
        return self._agent.ask(SYSTEM_PROMPT, question, self._tools(user_id))

    def _tools(self, user_id: uuid.UUID) -> list[BaseTool]:
        # The tools are built per call so they capture user_id from the session. The
        # model only chooses each tool's arguments, so it can never read another user's
        # data. Each tool only calls its analytics method.
        analytics = self._analytics

        @tool(
            description=(
                "Returns the user's total income, total expenses, balance and savings "
                "rate for a month. Use it for questions about how the user did overall, "
                "such as whether they earned more than they spent or how much of their "
                "income they kept. balance is income minus expenses minus money moved "
                "to savings. savings_rate is the percentage of income that wasn't "
                f"spent, and is null when there was no income. {CURRENCY_NOTE} No "
                "currencies means no transactions that month."
            )
        )
        def get_financial_summary(month: Month) -> FinancialSummary:
            return analytics.get_financial_summary(user_id, month)

        @tool(
            description=(
                "Returns the user's total expenses and number of expense transactions "
                "for each month from from_month to to_month, both included, at most 12 "
                "months. Use it for spending trends over several months. Every month of "
                "the range is listed, with 0 for months without expenses. "
                f"{CURRENCY_NOTE} No currencies means no spending in the range."
            )
        )
        def get_monthly_expenses(from_month: Month, to_month: Month) -> MonthlyExpenses:
            return analytics.get_monthly_expenses(user_id, from_month, to_month)

        @tool(
            description=(
                "Returns the user's spending per expense category for a month, largest "
                "first. Use it for questions about where the money went. share is the "
                "category's percentage of that currency's total. "
                f"{CURRENCY_NOTE} No currencies means no spending that month."
            )
        )
        def get_expenses_by_category(month: Month) -> ExpenseBreakdown:
            return analytics.get_expenses_by_category(user_id, month)

        @tool(
            description=(
                "Compares the user's spending between two months: both totals, the "
                "change and the change in percent, and how each expense category "
                "changed, largest change first. change is to_month minus from_month, so "
                "a positive change means more was spent. change_percent is null when "
                "nothing was spent in from_month. Categories with no spending in one "
                f"month show 0 for it. {CURRENCY_NOTE}"
            )
        )
        def compare_monthly_spending(
            from_month: Month, to_month: Month
        ) -> SpendingComparison:
            return analytics.compare_monthly_spending(user_id, from_month, to_month)

        return [
            get_financial_summary,
            get_monthly_expenses,
            get_expenses_by_category,
            compare_monthly_spending,
        ]
