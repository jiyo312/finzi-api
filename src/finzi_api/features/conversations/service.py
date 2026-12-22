import logging
import uuid
from datetime import datetime
from typing import Annotated

from langchain.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage
from langchain.tools import BaseTool, tool
from pydantic import Field

from finzi_api.core.errors import NotFoundError
from finzi_api.features.analytics.schemas import (
    ExpenseBreakdown,
    FinancialSummary,
    MonthlyExpenses,
    SpendingComparison,
)
from finzi_api.features.analytics.service import AnalyticsService

from .interfaces import IAgent, IConversationRepository
from .schemas import (
    ChatResponse,
    ConversationCreate,
    ConversationResponse,
    ConversationUpdate,
    CurrentDateTime,
    MessageResponse,
    StoredMessage,
)

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
You are a helpful financial assistant. 
Assume this current year when the user doesn't explicitly state the year
Call get_current_datetime for the current date, or to resolve "this month", "last
month" or "today"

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


def _to_langchain(message: StoredMessage) -> AnyMessage:
    # Turns a saved message into the message type the agent takes
    if message.role == "human":
        return HumanMessage(message.content)

    if message.role == "ai" and message.tool_calls:
        # Not the final answer: only the tool calls are replayed, with no content
        return AIMessage("", tool_calls=message.tool_calls)

    if message.role == "tool":
        return ToolMessage(
            message.content,
            tool_call_id=message.tool_call_id or "",
            name=message.tool_name,
        )

    # An AI message without tool calls is the final answer
    return AIMessage(message.content)


def _to_stored(message: AnyMessage, response: ChatResponse) -> StoredMessage:
    # Turns a message the agent produced into the form saved in the messages table
    if isinstance(message, ToolMessage):
        return StoredMessage(
            role="tool",
            content=message.text,
            tool_call_id=message.tool_call_id,
            tool_name=message.name,
        )
    if isinstance(message, AIMessage):
        tool_calls = [dict(call) for call in message.tool_calls]
        if tool_calls:
            # A message that asks for tools keeps only the calls, not its content (the
            # reasoning and function_call blocks); the calls are enough to replay it
            return StoredMessage(role="ai", content="", tool_calls=tool_calls)
        # An AI message without tool calls is the final answer. Its content is the
        # structured response as JSON, so a table or chart isn't lost when the
        # conversation is read again.
        return StoredMessage(role="ai", content=response.model_dump_json())
    raise ValueError(f"Unexpected message type {type(message).__name__}")


class AgentService:
    def __init__(
        self,
        agent: IAgent,
        analytics: AnalyticsService,
        conversation_repository: IConversationRepository,
    ):
        self._agent = agent
        self._analytics = analytics
        self._conversation_repository = conversation_repository

    def chat(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID, content: str
    ) -> ChatResponse:
        """Answer the user's message in a conversation and save both messages.

        Args:
            user_id: The signed-in user. The tools only read this user's data.
            conversation_id: The conversation the message belongs to.
            content: The message as the user typed it.

        Returns:
            The answer as plain text, with an optional table or chart.

        Raises:
            NotFoundError: If the conversation doesn't exist or isn't the user's.
            BadGatewayError: If the model could not be reached or gave no answer.
        """
        repository = self._conversation_repository

        # 1. Only the owner may add to a conversation. A missing one and someone
        # else's look the same, so ids can't be probed.
        if not repository.belongs_to(user_id, conversation_id):
            raise NotFoundError("Conversation not found")

        # 2. Save the question first, so it is kept even if the model fails
        repository.add_message(
            conversation_id, StoredMessage(role="human", content=content)
        )

        # 3. The whole conversation, including the question just saved
        history = repository.list_messages(conversation_id)
        logger.info(
            "History of conversation %s: %s of %s, fields %s\n%r",
            conversation_id,
            type(history).__name__,
            StoredMessage.__name__,
            list(StoredMessage.model_fields),
            history,
        )

        # 4. The agent answers with the conversation as context
        answer = self._agent.ask(
            SYSTEM_PROMPT,
            [_to_langchain(message) for message in history],
            self._tools(user_id),
        )

        # 5. Save what the agent added, in order: the AI messages that asked for tools,
        # the tool results, and the final AI message. The final one holds the whole
        # response, so a table or chart isn't lost when the conversation is read again.
        for message in answer.messages:
            repository.add_message(
                conversation_id, _to_stored(message, answer.response)
            )

        # 6. Return the response
        return answer.response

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

        @tool(
            description=(
                "Returns the server's current date, month, time, weekday and time "
                "zone. Use it whenever the answer depends on today's date, such as "
                "'this month', 'last month', 'this year' or 'today', to work out the "
                "month to pass to the other tools."
            )
        )
        def get_current_datetime() -> CurrentDateTime:
            now = datetime.now().astimezone()
            offset = now.strftime("%z")
            return CurrentDateTime(
                date=now.strftime("%Y-%m-%d"),
                month=now.strftime("%Y-%m"),
                time=now.strftime("%H:%M:%S"),
                weekday=now.strftime("%A"),
                timezone=f"UTC{offset[:3]}:{offset[3:]}",
                iso=now.isoformat(timespec="seconds"),
            )

        return [
            get_current_datetime,
            get_financial_summary,
            get_monthly_expenses,
            get_expenses_by_category,
            compare_monthly_spending,
        ]


class ConversationService:
    def __init__(self, conversation_repository: IConversationRepository):
        self._conversation_repository = conversation_repository

    def create(
        self, user_id: uuid.UUID, data: ConversationCreate
    ) -> ConversationResponse:
        conversation = ConversationResponse(id=uuid.uuid4(), title=data.title)
        self._conversation_repository.create(conversation, user_id)
        return conversation

    def list_all(self, user_id: uuid.UUID) -> list[ConversationResponse]:
        return self._conversation_repository.list_all(user_id)

    def rename(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID, data: ConversationUpdate
    ) -> ConversationResponse:
        """Raises NotFoundError if the conversation doesn't exist or isn't the user's."""
        if not self._conversation_repository.rename(
            user_id, conversation_id, data.title
        ):
            raise NotFoundError("Conversation not found")
        return ConversationResponse(id=conversation_id, title=data.title)

    def delete(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> None:
        """Raises NotFoundError if the conversation doesn't exist or isn't the user's."""
        if not self._conversation_repository.delete(user_id, conversation_id):
            raise NotFoundError("Conversation not found")

    def list_messages(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> list[MessageResponse]:
        """Read what was said in a conversation, oldest first.

        Tool messages and AI messages without content (the ones that only ask for
        tool calls) are left out, since the user never saw them.

        Raises:
            NotFoundError: If the conversation doesn't exist or isn't the user's.
        """
        repository = self._conversation_repository
        if not repository.belongs_to(user_id, conversation_id):
            raise NotFoundError("Conversation not found")

        messages = []
        for stored in repository.list_messages(conversation_id):
            if stored.role == "tool" or not stored.content.strip():
                continue
            # A saved ai message is a ChatResponse as JSON; show its text and visual
            content, visual = stored.content, None
            if stored.role == "ai":
                try:
                    response = ChatResponse.model_validate_json(stored.content)
                    content, visual = response.answer, response.visual
                except ValueError:
                    pass
            # id and created_at are always set on a message read from the table
            assert stored.id is not None and stored.created_at is not None
            messages.append(
                MessageResponse(
                    id=stored.id,
                    role=stored.role,
                    content=content,
                    visual=visual,
                    created_at=stored.created_at,
                )
            )
        return messages
