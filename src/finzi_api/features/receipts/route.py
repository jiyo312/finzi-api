import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, UploadFile, status

from finzi_api.core.authentication.dependencies import get_current_user_id
from finzi_api.core.errors import BadRequestError
from finzi_api.core.users.dependencies import get_user_service
from finzi_api.core.users.service import UserService

from .dependencies import (
    get_receipt_extraction_service,
    get_receipt_reset_service,
    get_receipt_service,
    get_receipt_structure_service,
)
from .schemas import (
    ReceiptDetailResponse,
    ReceiptExtractionResponse,
    ReceiptResetResponse,
    ReceiptResponse,
    ReceiptStructureResponse,
)
from .service import ReceiptService

router = APIRouter(prefix="/receipts", tags=["receipts"])


@router.post("", response_model=ReceiptResponse, status_code=status.HTTP_201_CREATED)
def upload_receipt(
    file: list[UploadFile],
    service: Annotated[ReceiptService, Depends(get_receipt_service)],
    # The router already requires a session; FastAPI reuses that result here
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> ReceiptResponse:
    # Accept only one file per request (400 otherwise)
    if len(file) != 1:
        raise BadRequestError("Upload exactly one file")

    # Hand the single file to the service for validation and storage
    receipt = file[0]
    return service.upload(
        user_id=user_id,
        filename=receipt.filename or "receipt",
        content_type=receipt.content_type or "",
        fileobj=receipt.file,
    )


@router.get("", response_model=list[ReceiptDetailResponse])
def list_receipts(
    service: Annotated[ReceiptService, Depends(get_receipt_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ReceiptDetailResponse]:
    # The user's receipts only, newest first, paged with limit and offset
    return service.list_all(user_id, limit, offset)


@router.delete("/all", response_model=ReceiptResetResponse)
def reset_receipts(
    service: Annotated[ReceiptService, Depends(get_receipt_reset_service)],
) -> ReceiptResetResponse:
    # Testing only: wipes all receipt rows (and their transactions) and files in S3
    return service.reset()


@router.get("/{receipt_id}", response_model=ReceiptDetailResponse)
def get_receipt(
    receipt_id: uuid.UUID,
    service: Annotated[ReceiptService, Depends(get_receipt_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> ReceiptDetailResponse:
    # 404 if the receipt doesn't exist or belongs to another user
    return service.get(user_id, receipt_id)


@router.post("/{receipt_id}/extract", response_model=ReceiptExtractionResponse)
def extract_receipt_text(
    receipt_id: uuid.UUID,
    service: Annotated[ReceiptService, Depends(get_receipt_extraction_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> ReceiptExtractionResponse:
    # Synchronous: runs OCR in this request (a few seconds per image on CPU)
    return service.extract(user_id, receipt_id)


@router.post("/{receipt_id}/structure", response_model=ReceiptStructureResponse)
def structure_receipt_text(
    receipt_id: uuid.UUID,
    service: Annotated[ReceiptService, Depends(get_receipt_structure_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> ReceiptStructureResponse:
    # Sends the OCR text saved by /extract to the LLM and saves the structured fields.
    # The user's default currency is used when the receipt has no currency clue.
    default_currency = user_service.get(user_id).default_currency
    return service.structure(user_id, receipt_id, default_currency)
