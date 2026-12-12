import uuid
from typing import Any, BinaryIO

from langchain_core.prompts import ChatPromptTemplate
from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from finzi_api.core.errors import AppError
from finzi_api.infrastructure.llm.OpenAIClient import OpenAIClient
from finzi_api.infrastructure.ocr.EasyOcrClient import EasyOcrClient
from finzi_api.infrastructure.storage.S3Client import S3Client

from .interfaces import (
    IReceiptFileStorage,
    IReceiptLLM,
    IReceiptRepository,
    IReceiptTextExtractor,
)
from finzi_api.features.transactions.models import Transaction, TransactionItem

from .models import Receipt
from .schemas import ExtractedLine, ReceiptDetailResponse, StructuredReceipt


class PostgresReceiptRepository(IReceiptRepository):
    """Stores receipt records in the Postgres ``receipts`` table."""

    def __init__(self, session: Session):
        self._session = session

    def create(self, receipt_id: str, user_id: str | None, file_url: str, status: str) -> None:
        receipt = Receipt(
            id=uuid.UUID(receipt_id),
            user_id=uuid.UUID(user_id) if user_id else None,
            file_url=file_url,
            status=status,
        )
        try:
            self._session.add(receipt)
            self._session.commit()
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to save receipt record") from exc

    def get(self, receipt_id: uuid.UUID) -> ReceiptDetailResponse | None:
        try:
            receipt = self._session.get(Receipt, receipt_id)
        except SQLAlchemyError as exc:
            raise AppError("Failed to read receipt record") from exc
        if receipt is None:
            return None
        return ReceiptDetailResponse(
            id=receipt.id,
            key=receipt.file_url,
            status=receipt.status,
            extracted_data=receipt.extracted_data,
            created_at=receipt.created_at,
        )

    def update_extraction(
        self, receipt_id: uuid.UUID, status: str, extracted_data: dict[str, Any] | None
    ) -> None:
        try:
            receipt = self._session.get(Receipt, receipt_id)
            if receipt is None:
                raise AppError("Receipt record disappeared during extraction")
            receipt.status = status
            receipt.extracted_data = extracted_data
            self._session.commit()
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to save extracted data") from exc

    def delete_all(self) -> int:
        try:
            count = self._session.scalar(select(func.count()).select_from(Receipt)) or 0
            # Delete children first (items, then transactions), then the receipts
            self._session.execute(delete(TransactionItem))
            self._session.execute(delete(Transaction))
            self._session.execute(delete(Receipt))
            self._session.commit()
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to delete receipt records") from exc
        return count


class S3ReceiptFileStorage(IReceiptFileStorage):
    """Stores receipt files in S3."""

    def __init__(self, client: S3Client):
        self._client = client

    def save(self, key: str, fileobj: BinaryIO, content_type: str) -> None:
        self._client.upload(key, fileobj, content_type)

    def load(self, key: str) -> bytes:
        return self._client.download(key)

    def delete_all(self) -> int:
        return self._client.delete_prefix("receipts/")


class EasyOcrReceiptTextExtractor(IReceiptTextExtractor):
    """Reads receipt text with EasyOCR."""

    def __init__(self, client: EasyOcrClient):
        self._client = client

    def extract(self, image: bytes) -> list[ExtractedLine]:
        return [
            ExtractedLine(text=line.text, confidence=line.confidence, bbox=line.bbox)
            for line in self._client.read_text(image)
        ]


_STRUCTURE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You read OCR text from a receipt and extract its fields. "
            "Return the merchant name, the transaction date, "
            "the total amount and the purchased items with their amounts. "
            "Every amount must be a plain number such as 45.93: "
            "no currency symbol or code (no $, ₱, PHP, USD), "
            "no thousands separators and no spaces. "
            "Do not return subtotal, tax, cash, change or payment lines as items. "
            "The text may contain OCR mistakes; correct obvious ones. "
            "Do not invent items or amounts that are not in the text.",
        ),
        ("human", "{receipt_text}"),
    ]
)


class OpenAIReceiptStructureOutput(IReceiptLLM):
    """Turns OCR text into a ``StructuredReceipt`` with a LangChain ``ChatOpenAI`` model."""

    def __init__(self, client: OpenAIClient):
        # Structured output makes the model return JSON that matches the schema,
        # which LangChain parses into a StructuredReceipt
        self._chain = _STRUCTURE_PROMPT | client.chat_model.with_structured_output(
            StructuredReceipt
        )

    def structure(self, text: str) -> StructuredReceipt:
        try:
            result = self._chain.invoke({"receipt_text": text})
        except Exception as exc:  # LangChain/OpenAI raise many error types
            raise AppError("Failed to structure receipt text") from exc
        if not isinstance(result, StructuredReceipt):
            raise AppError("Failed to structure receipt text")
        return result
