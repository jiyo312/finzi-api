import uuid
from typing import Annotated

from fastapi import Cookie, Depends

from finzi_api.core.errors import UnauthorizedError
from finzi_api.core.sessions.dependencies import get_session_service
from finzi_api.core.sessions.service import SessionService


def get_current_user_id(
    session_service: Annotated[SessionService, Depends(get_session_service)],
    session_id: Annotated[str | None, Cookie()] = None,
) -> uuid.UUID:
    """Resolve the user id for the request's session cookie.

    Raises:
        UnauthorizedError: If the cookie is missing or has no valid session.
    """
    if not session_id:
        raise UnauthorizedError()
    session = session_service.get_valid(session_id)
    if session is None:
        raise UnauthorizedError()
    return session.user_id
