from typing import Annotated

from fastapi import APIRouter, Depends, status

from .dependencies import get_transaction_service
from .schemas import TransactionCreate, TransactionResponse
from .service import TransactionService

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.post("", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
def create_transaction(
    body: TransactionCreate,
    service: Annotated[TransactionService, Depends(get_transaction_service)],
) -> TransactionResponse:
    return service.create(body)
