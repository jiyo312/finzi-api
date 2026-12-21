from functools import lru_cache

from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from finzi_api.config import get_settings
from finzi_api.core.errors import ServiceUnavailableError


class OpenAIClient:
    """Thin wrapper around a LangChain ``ChatOpenAI`` model."""

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout: float = 30.0,
        max_retries: int = 2,
        temperature: float | None = 0,  # extraction should be repeatable
        reasoning_effort: str | None = None,
    ):
        self._llm = ChatOpenAI(
            api_key=SecretStr(api_key),
            model=model,
            temperature=temperature,
            reasoning_effort=reasoning_effort,
            timeout=timeout,
            max_retries=max_retries,
        )

    @property
    def chat_model(self) -> ChatOpenAI:
        return self._llm


@lru_cache
def get_openai_client() -> OpenAIClient:
    settings = get_settings()
    if not settings.openai_api_key:
        raise ServiceUnavailableError("LLM unavailable")
    return OpenAIClient(settings.openai_api_key, settings.openai_model)


@lru_cache
def get_openai_ocr_client() -> OpenAIClient:
    settings = get_settings()
    if not settings.openai_api_key:
        raise ServiceUnavailableError("LLM unavailable")
    # Reading text off an image needs no reasoning; "none" keeps the request fast.
    # Temperature is left unset because reasoning models may reject a custom value.
    return OpenAIClient(
        settings.openai_api_key,
        settings.openai_ocr_model,
        timeout=60.0,
        temperature=None,
        reasoning_effort="none",
    )


@lru_cache
def get_openai_chat_client() -> OpenAIClient:
    settings = get_settings()
    if not settings.openai_api_key:
        raise ServiceUnavailableError("LLM unavailable")
    # Temperature is left unset because reasoning models may reject a custom value
    return OpenAIClient(
        settings.openai_api_key,
        settings.openai_chat_model,
        timeout=60.0,
        temperature=None,
    )
