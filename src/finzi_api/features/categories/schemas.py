import uuid
from typing import Literal

from pydantic import BaseModel, Field

# income and savings are recorded by hand; receipts are always an expense
CategoryType = Literal["income", "expense", "savings"]


class CategoryResponse(BaseModel):
    id: uuid.UUID
    name: str
    type: CategoryType
    # Tells the LLM when to use the category
    description: str


class CategorySuggestion(BaseModel):
    """The category the AI chose for a purchase, and why."""

    category: CategoryResponse
    reason: str


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    type: CategoryType
    description: str = Field(min_length=1, max_length=1000)


# Editing replaces every field, like the currencies PUT
CategoryUpdate = CategoryCreate
