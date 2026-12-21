import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from finzi_api.core.authentication.dependencies import get_current_user_id

from .dependencies import get_agent_service
from .schemas import ChatRequest, ChatResponse
from .service import AgentService

router = APIRouter(prefix="/chat", tags=["chats"])


@router.post("", response_model=ChatResponse)
def ask_llm(
    body: ChatRequest,
    service: Annotated[AgentService, Depends(get_agent_service)],
    # The signed-in user; the agent only reads this user's data
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> ChatResponse:
    # The answer as text, plus a table or chart when it helps
    return service.chat(user_id, body.message)
