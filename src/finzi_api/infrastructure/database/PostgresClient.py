from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import URL, Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from finzi_api.config import get_settings
from finzi_api.core.errors import ServiceUnavailableError


class PostgresClient:
    """Owns the SQLAlchemy engine and hands out database sessions."""

    def __init__(self, url: URL):
        # pool_pre_ping drops dead connections, for example after a database restart
        self._engine: Engine = create_engine(url, pool_pre_ping=True)
        self._session_factory = sessionmaker(bind=self._engine, expire_on_commit=False)

    def check(self) -> None:
        """Raise if the database can't be reached or won't run a query."""
        with self._engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    def get_session(self) -> Iterator[Session]:
        """Yield one database session per request and close it afterwards."""
        with self._session_factory() as session:
            yield session


@lru_cache
def get_postgres_client() -> PostgresClient:
    settings = get_settings()
    if not (settings.postgres_host and settings.postgres_user and settings.postgres_db):
        raise ServiceUnavailableError("Database unavailable")

    # URL.create escapes special characters in the password, so no manual encoding
    url = URL.create(
        drivername="postgresql+psycopg",
        username=settings.postgres_user,
        password=settings.postgres_password,
        host=settings.postgres_host,
        port=settings.postgres_port,
        database=settings.postgres_db,
    )
    return PostgresClient(url)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    yield from get_postgres_client().get_session()
