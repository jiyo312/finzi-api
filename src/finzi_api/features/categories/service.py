from .interfaces import ICategorizer, ICategoryRepository
from .schemas import CategoryResponse


class CategoryService:
    def __init__(self, category_repository: ICategoryRepository, categorizer: ICategorizer):
        self._category_repository = category_repository
        self._categorizer = categorizer

    def choose_for_purchase(self, merchant: str, item_names: list[str]) -> CategoryResponse:
        # Read the categories first, then let the LLM choose one of them for this purchase
        categories = self._category_repository.list_all()
        return self._categorizer.choose(merchant, item_names, categories)
