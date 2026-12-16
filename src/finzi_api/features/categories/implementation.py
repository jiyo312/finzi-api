import uuid

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from finzi_api.core.errors import AppError
from finzi_api.infrastructure.llm.OpenAIClient import OpenAIClient

from .interfaces import ICategorizer, ICategoryRepository
from .models import Category
from .schemas import CategoryResponse


class PostgresCategoryRepository(ICategoryRepository):
    """Reads categories from the Postgres ``categories`` table."""

    def __init__(self, session: Session):
        self._session = session

    def list_all(self) -> list[CategoryResponse]:
        try:
            rows = self._session.scalars(select(Category).order_by(Category.name)).all()
        except SQLAlchemyError as exc:
            raise AppError("Failed to read categories") from exc
        return [
            CategoryResponse(id=row.id, name=row.name, description=row.description)
            for row in rows
        ]


class _CategoryChoice(BaseModel):
    """The LLM's answer: the id of one of the categories it was given."""

    category_id: uuid.UUID = Field(
        description="The id of the best matching category, copied exactly from the list"
    )


_CATEGORIZE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You choose the category of a purchase from a receipt. "
            "Pick exactly one category from the list below and return its id, "
            "copied exactly. Use each category's description to decide which one "
            "fits best. Never invent a category or an id. "
            "If no category fits well, still return the closest one from the list.\n\n"
            "Categories:\n{categories}",
        ),
        ("human", "Merchant: {merchant}\nItems:\n{items}"),
    ]
)


class OpenAICategorizer(ICategorizer):
    """Chooses a category from a fixed list with a LangChain ``ChatOpenAI`` model."""

    def __init__(self, client: OpenAIClient):
        # Structured output makes the model return JSON with a single category id
        self._chain = _CATEGORIZE_PROMPT | client.chat_model.with_structured_output(
            _CategoryChoice
        )

    def choose(
        self, merchant: str, item_names: list[str], categories: list[CategoryResponse]
    ) -> CategoryResponse:
        if not categories:
            raise AppError("No categories are available")

        # With a single category there is nothing to decide, so skip the LLM call
        if len(categories) == 1:
            return categories[0]

        try:
            result = self._chain.invoke(
                {
                    "merchant": merchant,
                    "items": "\n".join(f"- {name}" for name in item_names),
                    "categories": "\n".join(
                        f"- {c.id}: {c.name}: {c.description}" for c in categories
                    ),
                }
            )
        except Exception as exc:  # LangChain/OpenAI raise many error types
            raise AppError("Failed to choose a category") from exc
        if not isinstance(result, _CategoryChoice):
            raise AppError("Failed to choose a category")

        # Accept only an id from the list, so the LLM can't invent a category
        for category in categories:
            if category.id == result.category_id:
                return category
        raise AppError("Failed to choose a category")
