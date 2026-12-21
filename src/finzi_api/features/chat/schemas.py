from typing import Literal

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
    message: str


class ChatResponse(BaseModel):
    answer: str = Field(description="The answer as plain text")
    # A plain union, not a discriminated one: OpenAI's strict structured output doesn't
    # support the oneOf keyword a discriminator produces. Pydantic still tells the
    # blocks apart by their type field.
    visual: TableBlock | PieChartBlock | BarChartBlock | None = Field(
        description="A visual that shows the answer's numbers, or null when plain text "
        "is enough"
    )
