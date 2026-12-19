import uuid

from finzi_api.core.errors import AppError, NotFoundError

from .interfaces import ICategorizer, ICategoryRepository
from .schemas import (
    CategoryCreate,
    CategoryResponse,
    CategorySuggestion,
    CategoryUpdate,
)


class CategoryService:
    def __init__(
        self,
        category_repository: ICategoryRepository,
        categorizer: ICategorizer | None = None,
    ):
        # The categorizer is optional so that managing categories doesn't need an OpenAI key
        self._category_repository = category_repository
        self._categorizer = categorizer

    def list_all(self, user_id: uuid.UUID) -> list[CategoryResponse]:
        return self._category_repository.list_all(user_id)

    def get(self, user_id: uuid.UUID, category_id: uuid.UUID) -> CategoryResponse:
        # 404 if the category doesn't exist or belongs to another user
        category = self._category_repository.get(user_id, category_id)
        if category is None:
            raise NotFoundError("Category not found")
        return category

    def create(self, user_id: uuid.UUID, data: CategoryCreate) -> CategoryResponse:
        category = CategoryResponse(
            id=uuid.uuid4(),
            name=data.name.strip(),
            type=data.type,
            description=data.description.strip(),
        )
        self._category_repository.create(user_id, category)
        return category

    def update(
        self, user_id: uuid.UUID, category_id: uuid.UUID, data: CategoryUpdate
    ) -> CategoryResponse:
        self.get(user_id, category_id)
        category = CategoryResponse(
            id=category_id,
            name=data.name.strip(),
            type=data.type,
            description=data.description.strip(),
        )
        self._category_repository.update(user_id, category)
        return category

    def delete(self, user_id: uuid.UUID, category_id: uuid.UUID) -> None:
        # 404 if not the user's; 409 from the repository if transactions still use it
        self.get(user_id, category_id)
        self._category_repository.delete(user_id, category_id)

    def suggest_for_purchase(
        self, user_id: uuid.UUID, merchant: str, item_names: list[str]
    ) -> CategorySuggestion:
        if self._categorizer is None:
            raise RuntimeError("CategoryService was built without a categorizer")

        # A receipt is always spending, so the LLM chooses only from expense categories
        categories = self._category_repository.list_all(user_id, "expense")
        if not categories:
            raise AppError("Add an expense category before saving a receipt")
        return self._categorizer.choose(merchant, item_names, categories)
