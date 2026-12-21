from typing import Annotated

from fastapi import Depends

from finzi_api.features.analytics.dependencies import get_analytics_service
from finzi_api.features.analytics.service import AnalyticsService
from finzi_api.infrastructure.llm.OpenAIClient import get_openai_chat_client

from .implementation import OpenAIAgent
from .interfaces import IAgent
from .service import AgentService


def get_openai_agent() -> IAgent:
    # Answers with the OpenAI model set in OPENAI_CHAT_MODEL
    return OpenAIAgent(get_openai_chat_client())


def get_agent_service(
    agent: Annotated[IAgent, Depends(get_openai_agent)],
    analytics: Annotated[AnalyticsService, Depends(get_analytics_service)],
) -> AgentService:
    return AgentService(agent, analytics)
