import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, UploadFile, status

from finzi_api.core.errors import BadRequestError

from .dependencies import get_receipt_extraction_service, get_receipt_service
from .schemas import ReceiptDetailResponse, ReceiptExtractionResponse, ReceiptResponse
from .service import ReceiptService

router = APIRouter(prefix="/receipts", tags=["receipts"])


@router.post("", response_model=ReceiptResponse, status_code=status.HTTP_201_CREATED)
def upload_receipt(
    file: list[UploadFile],
    service: Annotated[ReceiptService, Depends(get_receipt_service)],
) -> ReceiptResponse:
    # Accept only one file per request (400 otherwise)
    if len(file) != 1:
        raise BadRequestError("Upload exactly one file")

    # Hand the single file to the service for validation and storage
    receipt = file[0]
    return service.upload(
        filename=receipt.filename or "receipt",
        content_type=receipt.content_type or "",
        fileobj=receipt.file,
    )


@router.get("/{receipt_id}", response_model=ReceiptDetailResponse)
def get_receipt(
    receipt_id: uuid.UUID,
    service: Annotated[ReceiptService, Depends(get_receipt_service)],
) -> ReceiptDetailResponse:
    return service.get(receipt_id)


@router.post("/{receipt_id}/extract", response_model=ReceiptExtractionResponse)
def extract_receipt_text(
    receipt_id: uuid.UUID,
    service: Annotated[ReceiptService, Depends(get_receipt_extraction_service)],
) -> ReceiptExtractionResponse:
    # Synchronous: runs OCR in this request (a few seconds per image on CPU)
    return service.extract(receipt_id)
