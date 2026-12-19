import uuid

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from finzi_api.core.errors import AppError, ConflictError
from finzi_api.infrastructure.llm.OpenAIClient import OpenAIClient

from .interfaces import ICategorizer, ICategoryRepository
from .models import Category
from .schemas import CategoryResponse, CategorySuggestion, CategoryType


def _to_response(row: Category) -> CategoryResponse:
    return CategoryResponse(
        id=row.id, name=row.name, type=row.type, description=row.description
    )


class PostgresCategoryRepository(ICategoryRepository):
    """Stores each user's categories in the Postgres ``categories`` table."""

    def __init__(self, session: Session):
        self._session = session

    def _find(self, user_id: uuid.UUID, category_id: uuid.UUID) -> Category | None:
        # Filter by owner too, so another user's category looks the same as a missing one
        return self._session.scalars(
            select(Category).where(
                Category.id == category_id, Category.user_id == user_id
            )
        ).one_or_none()

    def list_all(
        self, user_id: uuid.UUID, category_type: CategoryType | None = None
    ) -> list[CategoryResponse]:
        statement = select(Category).where(Category.user_id == user_id)
        if category_type is not None:
            statement = statement.where(Category.type == category_type)
        try:
            rows = self._session.scalars(statement.order_by(Category.name)).all()
        except SQLAlchemyError as exc:
            raise AppError("Failed to read categories") from exc
        return [_to_response(row) for row in rows]

    def get(
        self, user_id: uuid.UUID, category_id: uuid.UUID
    ) -> CategoryResponse | None:
        try:
            row = self._find(user_id, category_id)
        except SQLAlchemyError as exc:
            raise AppError("Failed to read category") from exc
        return _to_response(row) if row else None

    def create(self, user_id: uuid.UUID, category: CategoryResponse) -> None:
        row = Category(
            id=category.id,
            user_id=user_id,
            name=category.name,
            type=category.type,
            description=category.description,
        )
        try:
            self._session.add(row)
            self._session.commit()
        except IntegrityError as exc:
            # The unique (user_id, name) constraint failed
            self._session.rollback()
            raise ConflictError(
                f"You already have a category named {category.name}"
            ) from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to save category") from exc

    def update(self, user_id: uuid.UUID, category: CategoryResponse) -> None:
        try:
            row = self._find(user_id, category.id)
            if row is None:
                raise AppError("Category disappeared during the update")
            row.name = category.name
            row.type = category.type
            row.description = category.description
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                f"You already have a category named {category.name}"
            ) from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to save category") from exc

    def delete(self, user_id: uuid.UUID, category_id: uuid.UUID) -> None:
        try:
            row = self._find(user_id, category_id)
            if row is None:
                return
            self._session.delete(row)
            self._session.commit()
        except IntegrityError as exc:
            # The foreign keys from transactions and transaction_items block the delete
            self._session.rollback()
            raise ConflictError(
                "This category is used by transactions. Move them to another category first."
            ) from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to delete category") from exc


class _CategoryChoice(BaseModel):
    """The LLM's answer: the id of one of the categories it was given."""

    category_id: uuid.UUID = Field(
        description="The id of the best matching category, copied exactly from the list"
    )
    reason: str = Field(
        description=(
            "One short sentence saying why this category fits, naming the merchant or "
            "items that pointed to it"
        )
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
    ) -> CategorySuggestion:
        if not categories:
            raise AppError("No categories are available")

        # With a single category there is nothing to decide, so skip the LLM call
        if len(categories) == 1:
            return CategorySuggestion(
                category=categories[0], reason="It is your only expense category"
            )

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
                return CategorySuggestion(
                    category=category, reason=result.reason.strip()
                )
        raise AppError("Failed to choose a category")
