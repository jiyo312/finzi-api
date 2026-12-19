import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from finzi_api.core.authentication.dependencies import get_current_user_id

from .dependencies import get_transaction_read_service, get_transaction_service
from .schemas import TransactionCreate, TransactionResponse
from .service import TransactionService

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("", response_model=list[TransactionResponse])
def list_transactions(
    service: Annotated[TransactionService, Depends(get_transaction_read_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[TransactionResponse]:
    # The user's transactions only, newest first, paged with limit and offset
    return service.list_all(user_id, limit, offset)


@router.post(
    "", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED
)
def create_transaction(
    body: TransactionCreate,
    service: Annotated[TransactionService, Depends(get_transaction_service)],
    # The router already requires a session; FastAPI reuses that result here
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> TransactionResponse:
    return service.create(user_id, body)
