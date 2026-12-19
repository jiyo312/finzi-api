import uuid
from abc import ABC, abstractmethod

from .schemas import CategoryResponse, CategorySuggestion, CategoryType


class ICategoryRepository(ABC):
    """Contract for reading and changing a user's categories."""

    @abstractmethod
    def list_all(
        self, user_id: uuid.UUID, category_type: CategoryType | None = None
    ) -> list[CategoryResponse]:
        """Read the user's categories, sorted by name.

        Args:
            user_id: The user whose categories are read.
            category_type: Only return categories of this type, or all when ``None``.

        Returns:
            The categories. Empty if the user has none.

        Raises:
            AppError: If the categories could not be read.
        """

    @abstractmethod
    def get(
        self, user_id: uuid.UUID, category_id: uuid.UUID
    ) -> CategoryResponse | None:
        """Find one of the user's categories.

        Returns:
            The category, or ``None`` if the user has no category with that id.

        Raises:
            AppError: If the category could not be read.
        """

    @abstractmethod
    def create(self, user_id: uuid.UUID, category: CategoryResponse) -> None:
        """Insert a category for the user.

        Raises:
            ConflictError: If the user already has a category with that name.
            AppError: If the category could not be saved.
        """

    @abstractmethod
    def update(self, user_id: uuid.UUID, category: CategoryResponse) -> None:
        """Replace the name, type and description of one of the user's categories.

        Raises:
            ConflictError: If the user already has another category with that name.
            AppError: If the category could not be saved.
        """

    @abstractmethod
    def delete(self, user_id: uuid.UUID, category_id: uuid.UUID) -> None:
        """Delete one of the user's categories.

        Raises:
            ConflictError: If transactions still use the category.
            AppError: If the category could not be deleted.
        """


class ICategorizer(ABC):
    """Contract for choosing the category of a purchase."""

    @abstractmethod
    def choose(
        self, merchant: str, item_names: list[str], categories: list[CategoryResponse]
    ) -> CategorySuggestion:
        """Pick the category that fits a purchase best.

        Args:
            merchant: Name of the merchant, for example ``"SM Supermarket"``.
            item_names: Names of the purchased items.
            categories: The categories to choose from. The result is always
                one of these; a new category is never created.

        Returns:
            The chosen category and a short reason, for example ``"The items are
            vegetables and meat, bought at a supermarket"``.

        Raises:
            AppError: If a category could not be chosen.
        """
