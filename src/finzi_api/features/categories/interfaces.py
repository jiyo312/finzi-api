from abc import ABC, abstractmethod

from .schemas import CategoryResponse


class ICategoryRepository(ABC):
    """Contract for reading the categories a transaction can belong to."""

    @abstractmethod
    def list_all(self) -> list[CategoryResponse]:
        """Read every category, sorted by name.

        Returns:
            The categories. Empty if none have been added.

        Raises:
            AppError: If the categories could not be read.
        """


class ICategorizer(ABC):
    """Contract for choosing the category of a purchase."""

    @abstractmethod
    def choose(
        self, merchant: str, item_names: list[str], categories: list[CategoryResponse]
    ) -> CategoryResponse:
        """Pick the category that fits a purchase best.

        Args:
            merchant: Name of the merchant, for example ``"SM Supermarket"``.
            item_names: Names of the purchased items.
            categories: The categories to choose from. The result is always
                one of these; a new category is never created.

        Returns:
            The chosen category.

        Raises:
            AppError: If a category could not be chosen.
        """
