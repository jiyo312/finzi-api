import uuid
from abc import ABC, abstractmethod
from datetime import datetime

from .schemas import SessionResponse


class ISessionStore(ABC):
    """Contract for storing application login sessions."""

    @abstractmethod
    def create(
        self, session_id: str, user_id: uuid.UUID, expires_at: datetime
    ) -> SessionResponse:
        """Save a new session for a user.

        Args:
            session_id: Random, unguessable id that is also the cookie value.
            user_id: The logged-in user.
            expires_at: When the session stops being valid.

        Returns:
            The saved session.

        Raises:
            AppError: If the session could not be saved.
        """

    @abstractmethod
    def find_valid(self, session_id: str) -> SessionResponse | None:
        """Look up a session that has not expired.

        Args:
            session_id: The id taken from the session cookie.

        Returns:
            The session if it exists and has not expired, otherwise None.

        Raises:
            AppError: If the session could not be read.
        """

    @abstractmethod
    def delete(self, session_id: str) -> None:
        """Delete a session. Does nothing if it does not exist.

        Args:
            session_id: The id taken from the session cookie.

        Raises:
            AppError: If the session could not be deleted.
        """
