import uuid

from sqlalchemy import String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from finzi_api.infrastructure.database.base import Base


class Currency(Base):
    """A row of the ``currencies`` table (see infrastructure/db/init/003_create_currencies.sql)."""

    __tablename__ = "currencies"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, unique=True)
    currency_name: Mapped[str] = mapped_column(String(100), nullable=False)
    currency_symbol: Mapped[str] = mapped_column(String(8), nullable=False)
