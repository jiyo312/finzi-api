from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from finzi_api.infrastructure.database.PostgresClient import get_session

from .implementation import PostgresSessionStore
from .interfaces import ISessionStore
from .service import SessionService


def get_postgres_session_store(
    session: Annotated[Session, Depends(get_session)],
) -> ISessionStore:
    return PostgresSessionStore(session)


def get_session_service(
    session_store: Annotated[ISessionStore, Depends(get_postgres_session_store)],
) -> SessionService:
    return SessionService(session_store)
