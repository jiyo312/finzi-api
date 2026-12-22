from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from finzi_api.features.analytics.dependencies import get_analytics_service
from finzi_api.features.analytics.service import AnalyticsService
from finzi_api.infrastructure.database.PostgresClient import get_session
from finzi_api.infrastructure.llm.OpenAIClient import get_openai_chat_client

from .implementation import OpenAIAgent, PostgresConversationRepository
from .interfaces import IAgent, IConversationRepository
from .service import AgentService, ConversationService


def get_openai_agent() -> IAgent:
    # Answers with the OpenAI model set in OPENAI_CHAT_MODEL
    return OpenAIAgent(get_openai_chat_client())


def get_postgres_conversation_repository(
    session: Annotated[Session, Depends(get_session)],
) -> IConversationRepository:
    return PostgresConversationRepository(session)


def get_agent_service(
    agent: Annotated[IAgent, Depends(get_openai_agent)],
    analytics: Annotated[AnalyticsService, Depends(get_analytics_service)],
    repository: Annotated[
        IConversationRepository, Depends(get_postgres_conversation_repository)
    ],
) -> AgentService:
    return AgentService(agent, analytics, repository)


def get_conversation_service(
    repository: Annotated[
        IConversationRepository, Depends(get_postgres_conversation_repository)
    ],
) -> ConversationService:
    return ConversationService(repository)
