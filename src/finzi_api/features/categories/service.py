from .interfaces import ICategorizer, ICategoryRepository
from .schemas import CategoryResponse


class CategoryService:
    def __init__(
        self,
        category_repository: ICategoryRepository,
        categorizer: ICategorizer | None = None,
    ):
        # The categorizer is optional so that listing categories doesn't need an OpenAI key
        self._category_repository = category_repository
        self._categorizer = categorizer

    def list_all(self) -> list[CategoryResponse]:
        return self._category_repository.list_all()

    def choose_for_purchase(self, merchant: str, item_names: list[str]) -> CategoryResponse:
        if self._categorizer is None:
            raise RuntimeError("CategoryService was built without a categorizer")

        # Read the categories first, then let the LLM choose one of them for this purchase
        categories = self._category_repository.list_all()
        return self._categorizer.choose(merchant, item_names, categories)
