import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from langchain.messages import AnyMessage

from pydantic import BaseModel, Field

# The model fills these in as its structured response, so the field descriptions are
# instructions to it. Every field is required, with None where it can be empty, because
# OpenAI's strict structured output needs every field listed. Chart values are floats,
# because a Decimal's JSON schema uses a pattern that strict structured output rejects.


class TableBlock(BaseModel):
    """A table, for comparisons with several numbers per row."""

    type: Literal["table"]
    title: str = Field(description="A short title for the table")
    columns: list[str] = Field(description="The column headings")
    rows: list[list[str]] = Field(
        description="The rows, one string per column, with amounts formatted for "
        "reading, for example 1,250.00"
    )


class PieSlice(BaseModel):
    label: str = Field(description="What the slice is, for example a category name")
    value: float = Field(description="The slice's amount")


class PieChartBlock(BaseModel):
    """A pie chart, for parts of a whole in one currency."""

    type: Literal["pie_chart"]
    title: str = Field(description="A short title for the chart")
    currency: str = Field(description="The currency code of every value, e.g. PHP")
    slices: list[PieSlice] = Field(description="The slices, largest first")


class BarChartBlock(BaseModel):
    """A bar chart, for one value across several months or categories."""

    type: Literal["bar_chart"]
    title: str = Field(description="A short title for the chart")
    currency: str = Field(description="The currency code of every value, e.g. PHP")
    labels: list[str] = Field(
        description="The label of each bar, in order, for example months"
    )
    values: list[float] = Field(
        description="The value of each bar, in the same order as labels"
    )


class ChatRequest(BaseModel):
    content: str


class ChatResponse(BaseModel):
    answer: str = Field(description="The answer as plain text")
    # A plain union, not a discriminated one: OpenAI's strict structured output doesn't
    # support the oneOf keyword a discriminator produces. Pydantic still tells the
    # blocks apart by their type field.
    visual: TableBlock | PieChartBlock | BarChartBlock | None = Field(
        description="A visual that shows the answer's numbers, or null when plain text "
        "is enough"
    )
    link: str | None = Field(
        description="The download_url returned by create_pdf, when this answer gives "
        "the user a file; otherwise null. Copy it exactly."
    )
    link_label: str | None = Field(
        description="Short text for the link, such as the file name; null when link is "
        "null"
    )


class SavedChatResponse(ChatResponse):
    """A ChatResponse as read back from the table. Answers saved before links existed
    have no link fields, so they default to None here; the model's own output (the
    parent class) still requires every field."""

    link: str | None = None
    link_label: str | None = None


class CurrentDateTime(BaseModel):
    """The server's clock, as returned by the get_current_datetime tool."""

    date: str = Field(description="Today's date as YYYY-MM-DD")
    month: str = Field(description="The current month as YYYY-MM")
    time: str = Field(description="The time as HH:MM:SS, 24-hour")
    weekday: str = Field(description="The day of the week, for example Monday")
    timezone: str = Field(description="The server's time zone, for example UTC+08:00")
    iso: str = Field(description="The full date, time and UTC offset in ISO 8601")


class CreatedFile(BaseModel):
    """The file made by the create_pdf tool."""

    filename: str = Field(description="The name the file was saved under")
    download_url: str = Field(
        description="The path the user downloads the file from, to give to them"
    )


class ConversationCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class ConversationUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class ConversationResponse(BaseModel):
    id: uuid.UUID
    title: str | None


class StoredMessage(BaseModel):
    """One message of a conversation, as saved in the messages table."""

    # Set when the message is read from the table, not when it is saved
    id: uuid.UUID | None = None
    created_at: datetime | None = None
    role: Literal["human", "ai", "tool"]
    content: str
    # On a tool message: the tool call it answers and the tool that ran
    tool_call_id: str | None = None
    tool_name: str | None = None
    # On an ai message: the tool calls it requested, as LangChain dicts
    # ({"name", "args", "id"})
    tool_calls: list[dict[str, Any]] | None = None


@dataclass
class AgentAnswer:
    """What the agent produced for one question."""

    response: ChatResponse
    # The messages the agent added, oldest first: AI messages (some asking for tool
    # calls), the tool results, and the final AI message
    messages: list[AnyMessage]


class MessageResponse(BaseModel):
    """A message shown in the chat: what the user asked or what Finzi answered."""

    id: uuid.UUID
    role: Literal["human", "ai"]
    # The text of the message; for an ai message, the answer
    content: str
    # The table or chart of an ai message, if it had one
    visual: TableBlock | PieChartBlock | BarChartBlock | None = None
    # A file the answer links to, with the text to show for it
    link: str | None = None
    link_label: str | None = None
    created_at: datetime
