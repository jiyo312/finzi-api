from typing import Annotated

from fastapi import APIRouter, Depends, UploadFile, status

from finzi_api.core.errors import BadRequestError

from .dependencies import get_receipt_service
from .schemas import ReceiptResponse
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
