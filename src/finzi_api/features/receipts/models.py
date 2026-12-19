import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, String, Text, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from finzi_api.infrastructure.database.base import Base


class Receipt(Base):
    """A row of the ``receipts`` table (see infrastructure/db/init/001_create_receipts.sql)."""

    __tablename__ = "receipts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    # TODO: make non-nullable once users and authentication exist
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    file_url: Mapped[str] = mapped_column(Text, nullable=False)
    extracted_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime, server_default=func.now()
    )
