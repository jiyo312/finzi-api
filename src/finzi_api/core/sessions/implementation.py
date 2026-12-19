import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from finzi_api.core.errors import AppError

from .interfaces import ISessionStore
from .models import UserSession
from .schemas import SessionResponse


class PostgresSessionStore(ISessionStore):
    """Writes sessions to the Postgres ``user_session`` table."""

    def __init__(self, session: Session):
        self._session = session

    def create(
        self, session_id: str, user_id: uuid.UUID, expires_at: datetime
    ) -> SessionResponse:
        row = UserSession(session_id=session_id, user_id=user_id, expires_at=expires_at)
        try:
            self._session.add(row)
            self._session.commit()
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to create session") from exc
        return SessionResponse(
            session_id=session_id, user_id=user_id, expires_at=expires_at
        )

    def find_valid(self, session_id: str) -> SessionResponse | None:
        # Compare against the database clock so expiry does not depend on the API host's clock
        stmt = select(UserSession).where(
            UserSession.session_id == session_id,
            UserSession.expires_at > func.now(),
        )
        try:
            row = self._session.execute(stmt).scalar_one_or_none()
        except SQLAlchemyError as exc:
            raise AppError("Failed to read session") from exc
        if row is None:
            return None
        return SessionResponse(
            session_id=row.session_id, user_id=row.user_id, expires_at=row.expires_at
        )

    def delete(self, session_id: str) -> None:
        try:
            self._session.execute(
                delete(UserSession).where(UserSession.session_id == session_id)
            )
            self._session.commit()
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to delete session") from exc
