import asyncio
import logging
import os
import time
from collections.abc import Awaitable, Callable

import httpx
from botocore.exceptions import ClientError
from pydantic import BaseModel

from finzi_api.config import get_settings
from finzi_api.core.errors import ServiceUnavailableError
from finzi_api.infrastructure.database.PostgresClient import get_postgres_client
from finzi_api.infrastructure.email.GmailClient import get_gmail_client
from finzi_api.infrastructure.storage.S3Client import get_s3_client

logger = logging.getLogger(__name__)

# Seconds each check may take before it is reported as failed
CHECK_TIMEOUT = 10.0

OPENAI_MODELS_URL = "https://api.openai.com/v1/models"
GOOGLE_DISCOVERY_URL = "https://accounts.google.com/.well-known/openid-configuration"
LANGSMITH_DEFAULT_ENDPOINT = "https://api.smith.langchain.com"


class CheckResult(BaseModel):
    ok: bool
    latency_ms: int
    # Short reason when the check failed; never contains keys or passwords
    error: str | None = None


class NotConfiguredError(Exception):
    """A setting the check needs is empty."""


async def _s3() -> None:
    # boto3 is blocking, so run it off the event loop
    await asyncio.to_thread(get_s3_client().check)


async def _database() -> None:
    await asyncio.to_thread(get_postgres_client().check)


async def _openai() -> None:
    settings = get_settings()
    if not settings.openai_api_key:
        raise NotConfiguredError("OPENAI_API_KEY is empty")
    # Reading one model checks the key and that the chat model is available, and costs nothing
    async with httpx.AsyncClient(timeout=CHECK_TIMEOUT) as client:
        response = await client.get(
            f"{OPENAI_MODELS_URL}/{settings.openai_chat_model}",
            headers={"Authorization": f"Bearer {settings.openai_api_key}"},
        )
    response.raise_for_status()


async def _google() -> None:
    # The sign-in flow loads this document, so if it can't be fetched, login breaks
    async with httpx.AsyncClient(timeout=CHECK_TIMEOUT) as client:
        response = await client.get(GOOGLE_DISCOVERY_URL)
    response.raise_for_status()


async def _langsmith() -> None:
    api_key = os.environ.get("LANGSMITH_API_KEY", "")
    if not api_key:
        raise NotConfiguredError("LANGSMITH_API_KEY is empty")
    endpoint = os.environ.get("LANGSMITH_ENDPOINT", LANGSMITH_DEFAULT_ENDPOINT)
    # Listing one project checks both that LangSmith is reachable and that the key works
    async with httpx.AsyncClient(timeout=CHECK_TIMEOUT) as client:
        response = await client.get(
            f"{endpoint.rstrip('/')}/sessions",
            params={"limit": 1},
            headers={"x-api-key": api_key},
        )
    response.raise_for_status()


async def _gmail() -> None:
    await get_gmail_client().check()


async def _public_url() -> None:
    settings = get_settings()
    if not settings.public_api_url:
        raise NotConfiguredError("PUBLIC_API_URL is empty")
    # Calls this API through its public address, so DNS, TLS and the proxy are covered
    async with httpx.AsyncClient(timeout=CHECK_TIMEOUT) as client:
        response = await client.get(f"{settings.public_api_url}/health")
    response.raise_for_status()


CHECKS: dict[str, Callable[[], Awaitable[None]]] = {
    "s3": _s3,
    "database": _database,
    "openai": _openai,
    "google": _google,
    "langsmith": _langsmith,
    "gmail": _gmail,
    "public_url": _public_url,
}


def _describe(exc: Exception) -> str:
    """A short reason safe to return to the client."""
    if isinstance(exc, NotConfiguredError):
        return f"Not configured: {exc}"
    if isinstance(exc, ServiceUnavailableError):
        # Raised by the client factories when their settings are empty
        return f"Not configured: {exc.message}"
    if isinstance(exc, ClientError):
        # The AWS error code, for example 404, 403 or NoSuchBucket
        return f"AWS {exc.response.get('Error', {}).get('Code', 'ClientError')}"
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    if isinstance(exc, TimeoutError | httpx.TimeoutException):
        return "Timed out"
    # Exception class only: messages from drivers can include hosts or user names
    return type(exc).__name__


async def _run(name: str, check: Callable[[], Awaitable[None]]) -> CheckResult:
    started = time.perf_counter()
    try:
        await asyncio.wait_for(check(), timeout=CHECK_TIMEOUT)
        error = None
    except Exception as exc:  # any failure means the dependency is not usable
        logger.warning("Health check %s failed", name, exc_info=exc)
        error = _describe(exc)
    latency_ms = int((time.perf_counter() - started) * 1000)
    return CheckResult(ok=error is None, latency_ms=latency_ms, error=error)


async def run_checks() -> dict[str, CheckResult]:
    """Run every dependency check at the same time and return one result per name."""
    results = await asyncio.gather(*(_run(n, c) for n, c in CHECKS.items()))
    return dict(zip(CHECKS, results))
