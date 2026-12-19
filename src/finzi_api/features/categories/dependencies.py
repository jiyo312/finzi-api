from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from finzi_api.infrastructure.database.PostgresClient import get_session
from finzi_api.infrastructure.llm.OpenAIClient import get_openai_client

from .implementation import OpenAICategorizer, PostgresCategoryRepository
from .interfaces import ICategorizer, ICategoryRepository
from .service import CategoryService


def get_postgres_category_repository(
    session: Annotated[Session, Depends(get_session)],
) -> ICategoryRepository:
    return PostgresCategoryRepository(session)


def get_openai_categorizer() -> ICategorizer:
    return OpenAICategorizer(get_openai_client())


def get_category_read_service(
    category_repository: Annotated[
        ICategoryRepository, Depends(get_postgres_category_repository)
    ],
) -> CategoryService:
    # For reading only: no categorizer, so no OpenAI key is needed
    return CategoryService(category_repository)


def get_category_service(
    category_repository: Annotated[
        ICategoryRepository, Depends(get_postgres_category_repository)
    ],
    categorizer: Annotated[ICategorizer, Depends(get_openai_categorizer)],
) -> CategoryService:
    return CategoryService(category_repository, categorizer)
