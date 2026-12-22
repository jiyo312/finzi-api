import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from finzi_api.core.authentication.dependencies import get_current_user_id

from .dependencies import get_agent_service, get_conversation_service
from .files import MAX_FILENAME_LENGTH
from .schemas import (
    ChatRequest,
    ChatResponse,
    ConversationCreate,
    ConversationResponse,
    ConversationUpdate,
    MessageResponse,
)
from .service import AgentService, ConversationService

router = APIRouter(tags=["conversations"])


@router.post("/conversations/{conversation_id}/messages", response_model=ChatResponse)
def ask_llm(
    conversation_id: uuid.UUID,
    body: ChatRequest,
    service: Annotated[AgentService, Depends(get_agent_service)],
    # The signed-in user; the agent only reads this user's data
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> ChatResponse:
    # The answer as text, plus a table or chart when it helps
    return service.chat(user_id, conversation_id, body.content)


@router.post(
    "/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    body: ConversationCreate,
    service: Annotated[ConversationService, Depends(get_conversation_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> ConversationResponse:
    return service.create(user_id, body)


@router.get("/conversations", response_model=list[ConversationResponse])
def list_conversations(
    service: Annotated[ConversationService, Depends(get_conversation_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> list[ConversationResponse]:
    # All of the user's conversations
    return service.list_all(user_id)


@router.patch("/conversations/{conversation_id}", response_model=ConversationResponse)
def rename_conversation(
    conversation_id: uuid.UUID,
    body: ConversationUpdate,
    service: Annotated[ConversationService, Depends(get_conversation_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> ConversationResponse:
    # Changes the title; 404 if not the user's conversation
    return service.rename(user_id, conversation_id, body)


@router.delete(
    "/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_conversation(
    conversation_id: uuid.UUID,
    service: Annotated[ConversationService, Depends(get_conversation_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> None:
    # Deletes the conversation and its messages; 404 if not the user's
    service.delete(user_id, conversation_id)


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[MessageResponse],
)
def list_messages(
    conversation_id: uuid.UUID,
    service: Annotated[ConversationService, Depends(get_conversation_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> list[MessageResponse]:
    # What the user and Finzi said, oldest first; tool steps are left out
    return service.list_messages(user_id, conversation_id)


@router.get(
    "/conversations/{conversation_id}/file",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_file(
    conversation_id: uuid.UUID,
    filename: Annotated[str, Query(min_length=1, max_length=MAX_FILENAME_LENGTH)],
    service: Annotated[ConversationService, Depends(get_conversation_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> Response:
    # A PDF made in the user's own conversation; 404 for anyone else's
    data = service.get_file(user_id, conversation_id, filename)
    # get_file checked the filename, so it is safe to put in a header
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
