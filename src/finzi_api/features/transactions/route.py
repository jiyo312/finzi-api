from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from .dependencies import get_transaction_read_service, get_transaction_service
from .schemas import TransactionCreate, TransactionResponse
from .service import TransactionService

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("", response_model=list[TransactionResponse])
def list_transactions(
    service: Annotated[TransactionService, Depends(get_transaction_read_service)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[TransactionResponse]:
    # Newest first, paged with limit and offset
    return service.list_all(limit, offset)


@router.post("", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
def create_transaction(
    body: TransactionCreate,
    service: Annotated[TransactionService, Depends(get_transaction_service)],
) -> TransactionResponse:
    return service.create(body)
