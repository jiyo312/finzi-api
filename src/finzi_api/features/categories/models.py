import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from finzi_api.core.users import (
    models as _user_models,
)  # noqa: F401  registers the users table
from finzi_api.infrastructure.database.base import Base


class Category(Base):
    """A row of the ``categories`` table (see infrastructure/db/init/002_create_categories.sql).

    Each user owns their categories. New users get a copy of ``default_categories``.
    """

    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_categories_user_id_name"),
        CheckConstraint(
            "type IN ('income', 'expense', 'savings')", name="categories_type_check"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
