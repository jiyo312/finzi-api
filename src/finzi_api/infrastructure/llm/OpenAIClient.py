from functools import lru_cache

from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from finzi_api.config import get_settings
from finzi_api.core.errors import ServiceUnavailableError


class OpenAIClient:
    """Thin wrapper around a LangChain ``ChatOpenAI`` model."""

    def __init__(self, api_key: str, model: str, timeout: float = 30.0, max_retries: int = 2):
        self._llm = ChatOpenAI(
            api_key=SecretStr(api_key),
            model=model,
            temperature=0,  # extraction should be repeatable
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
