import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from .dependencies import get_currency_service
from .schemas import CurrencyCreate, CurrencyResponse, CurrencyUpdate
from .service import CurrencyService

router = APIRouter(prefix="/currencies", tags=["currencies"])


@router.get("", response_model=list[CurrencyResponse])
def list_currencies(
    service: Annotated[CurrencyService, Depends(get_currency_service)],
) -> list[CurrencyResponse]:
    # Every currency, sorted by code
    return service.list_all()


@router.post("", response_model=CurrencyResponse, status_code=status.HTTP_201_CREATED)
def create_currency(
    body: CurrencyCreate,
    service: Annotated[CurrencyService, Depends(get_currency_service)],
) -> CurrencyResponse:
    # 409 if the code already exists
    return service.create(body)


@router.get("/{currency_id}", response_model=CurrencyResponse)
def get_currency(
    currency_id: uuid.UUID,
    service: Annotated[CurrencyService, Depends(get_currency_service)],
) -> CurrencyResponse:
    return service.get(currency_id)


@router.put("/{currency_id}", response_model=CurrencyResponse)
def update_currency(
    currency_id: uuid.UUID,
    body: CurrencyUpdate,
    service: Annotated[CurrencyService, Depends(get_currency_service)],
) -> CurrencyResponse:
    # Replaces the code and the symbol; 409 if the new code belongs to another currency
    return service.update(currency_id, body)


@router.delete("/{currency_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_currency(
    currency_id: uuid.UUID,
    service: Annotated[CurrencyService, Depends(get_currency_service)],
) -> None:
    # 409 if transactions still use the currency
    service.delete(currency_id)
