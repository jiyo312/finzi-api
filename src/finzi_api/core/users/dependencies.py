from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from finzi_api.infrastructure.database.PostgresClient import get_session

from .implementation import PostgresUserRepository
from .interfaces import IUserRepository
from .service import UserService


def get_postgres_user_repository(
    session: Annotated[Session, Depends(get_session)],
) -> IUserRepository:
    return PostgresUserRepository(session)


def get_user_service(
    user_repository: Annotated[IUserRepository, Depends(get_postgres_user_repository)],
) -> UserService:
    return UserService(user_repository)
