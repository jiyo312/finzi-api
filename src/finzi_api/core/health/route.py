import os
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Response, status
from pydantic import BaseModel

from finzi_api.core.errors import NotFoundError, UnauthorizedError

from .service import CheckResult, run_checks

# Public: load balancers poll /health, and the public URL check calls it too
public_router = APIRouter(tags=["health"])


def require_health_token(
    x_health_token: Annotated[str | None, Header()] = None,
) -> None:
    """Allow the request only if it carries the HEALTH_CHECK_TOKEN secret.

    A token is used instead of a login session because a session check reads the
    database, so the endpoint would fail exactly when the database is down.

    Raises:
        NotFoundError: If HEALTH_CHECK_TOKEN is not set, which turns the endpoint off.
        UnauthorizedError: If the header is missing or wrong.
    """
    expected = os.environ.get("HEALTH_CHECK_TOKEN", "")
    if not expected:
        raise NotFoundError()
    if not x_health_token or not secrets.compare_digest(x_health_token, expected):
        raise UnauthorizedError()


# Makes outbound calls and signs in to Gmail, so it needs the token
router = APIRouter(
    prefix="/health", tags=["health"], dependencies=[Depends(require_health_token)]
)


class DependenciesHealth(BaseModel):
    status: Literal["ok", "degraded"]
    checks: dict[str, CheckResult]


@public_router.get("/health")
def health() -> dict[str, str]:
    # Only says the process is up and serving; it touches no other service
    return {"status": "ok"}


@router.get(
    "/dependencies",
    response_model=DependenciesHealth,
    responses={503: {"model": DependenciesHealth}},
)
async def dependencies_health(response: Response) -> DependenciesHealth:
    # Checks S3, the database, OpenAI, Google, LangSmith, Gmail and the public URL;
    # 503 if any of them fails, with the reason for each in the body
    checks = await run_checks()
    healthy = all(result.ok for result in checks.values())
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return DependenciesHealth(status="ok" if healthy else "degraded", checks=checks)
