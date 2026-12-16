import secrets
import uuid
from datetime import UTC, datetime, timedelta

from .interfaces import ISessionStore
from .schemas import SessionResponse

# How long a login lasts before the user has to sign in again
SESSION_LIFETIME = timedelta(days=7)


class SessionService:
    def __init__(self, session_store: ISessionStore):
        self._session_store = session_store

    def create_for_user(self, user_id: uuid.UUID) -> SessionResponse:
        # 32 random bytes, base64url-encoded: 43 characters, unguessable
        session_id = secrets.token_urlsafe(32)
        expires_at = datetime.now(UTC) + SESSION_LIFETIME
        return self._session_store.create(
            session_id=session_id,
            user_id=user_id,
            expires_at=expires_at,
        )

    def get_valid(self, session_id: str) -> SessionResponse | None:
        return self._session_store.find_valid(session_id)

    def end(self, session_id: str) -> None:
        self._session_store.delete(session_id)
