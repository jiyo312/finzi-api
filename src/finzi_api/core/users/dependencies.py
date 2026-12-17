from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from finzi_api.infrastructure.database.PostgresClient import get_session
from finzi_api.infrastructure.storage.S3Client import get_s3_client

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
    # The storage client is created when it is first needed, not for every request
    return UserService(
        user_repository,
        delete_files=lambda prefix: get_s3_client().delete_prefix(prefix),
    )
