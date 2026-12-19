from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from finzi_api.config import get_settings
from finzi_api.core.errors import NotFoundError
from finzi_api.features.categories.dependencies import get_category_service
from finzi_api.features.categories.service import CategoryService
from finzi_api.features.currencies.dependencies import get_currency_service
from finzi_api.features.currencies.service import CurrencyService
from finzi_api.infrastructure.database.PostgresClient import get_session
from finzi_api.infrastructure.llm.OpenAIClient import (
    get_openai_client,
    get_openai_ocr_client,
)
from finzi_api.infrastructure.storage.S3Client import get_s3_client

from .implementation import (
    OpenAIReceiptStructureOutput,
    OpenAIReceiptTextExtractor,
    PostgresReceiptRepository,
    S3ReceiptFileStorage,
)
from .interfaces import (
    IReceiptFileStorage,
    IReceiptLLM,
    IReceiptRepository,
    IReceiptTextExtractor,
)
from .service import ReceiptService


def get_s3_file_storage() -> IReceiptFileStorage:
    return S3ReceiptFileStorage(get_s3_client())


def get_postgres_receipt_repository(
    session: Annotated[Session, Depends(get_session)],
) -> IReceiptRepository:
    return PostgresReceiptRepository(session)


def get_openai_text_extractor() -> IReceiptTextExtractor:
    # Reads receipt images with the OpenAI vision model set in OPENAI_OCR_MODEL
    return OpenAIReceiptTextExtractor(get_openai_ocr_client())


def get_openai_receipt_llm() -> IReceiptLLM:
    return OpenAIReceiptStructureOutput(get_openai_client())


def get_receipt_service(
    file_storage: Annotated[IReceiptFileStorage, Depends(get_s3_file_storage)],
    receipt_repository: Annotated[
        IReceiptRepository, Depends(get_postgres_receipt_repository)
    ],
) -> ReceiptService:
    return ReceiptService(file_storage, receipt_repository)


def get_receipt_reset_service(
    file_storage: Annotated[IReceiptFileStorage, Depends(get_s3_file_storage)],
    receipt_repository: Annotated[
        IReceiptRepository, Depends(get_postgres_receipt_repository)
    ],
) -> ReceiptService:
    # Hide the endpoint (404) unless ALLOW_DATA_RESET=true is set
    if not get_settings().allow_data_reset:
        raise NotFoundError("Not found")
    return ReceiptService(file_storage, receipt_repository)


def get_receipt_extraction_service(
    file_storage: Annotated[IReceiptFileStorage, Depends(get_s3_file_storage)],
    receipt_repository: Annotated[
        IReceiptRepository, Depends(get_postgres_receipt_repository)
    ],
    text_extractor: Annotated[
        IReceiptTextExtractor, Depends(get_openai_text_extractor)
    ],
) -> ReceiptService:
    return ReceiptService(file_storage, receipt_repository, text_extractor)


def get_receipt_structure_service(
    file_storage: Annotated[IReceiptFileStorage, Depends(get_s3_file_storage)],
    receipt_repository: Annotated[
        IReceiptRepository, Depends(get_postgres_receipt_repository)
    ],
    receipt_llm: Annotated[IReceiptLLM, Depends(get_openai_receipt_llm)],
    currency_service: Annotated[CurrencyService, Depends(get_currency_service)],
    category_service: Annotated[CategoryService, Depends(get_category_service)],
) -> ReceiptService:
    return ReceiptService(
        file_storage,
        receipt_repository,
        receipt_llm=receipt_llm,
        currency_service=currency_service,
        category_service=category_service,
    )
