import base64
import uuid
from typing import Any, BinaryIO

from langchain_core.messages import HumanMessage
from langchain_core.prompts import ChatPromptTemplate
from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from finzi_api.core.errors import AppError
from finzi_api.features.currencies.schemas import CurrencyResponse
from finzi_api.infrastructure.llm.OpenAIClient import OpenAIClient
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

    def create(
        self, receipt_id: str, user_id: str | None, file_url: str, status: str
    ) -> None:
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

    def get(
        self, user_id: uuid.UUID, receipt_id: uuid.UUID
    ) -> ReceiptDetailResponse | None:
        # Filter by owner too, so another user's receipt looks the same as a missing one
        statement = select(Receipt).where(
            Receipt.id == receipt_id, Receipt.user_id == user_id
        )
        try:
            receipt = self._session.scalars(statement).one_or_none()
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

    def list_all(
        self, user_id: uuid.UUID, limit: int, offset: int
    ) -> list[ReceiptDetailResponse]:
        # Only the user's receipts, newest first; rows without a created_at sort last,
        # and the id keeps paging stable
        statement = (
            select(Receipt)
            .where(Receipt.user_id == user_id)
            .order_by(Receipt.created_at.desc().nullslast(), Receipt.id)
            .limit(limit)
            .offset(offset)
        )
        try:
            receipts = self._session.scalars(statement).all()
        except SQLAlchemyError as exc:
            raise AppError("Failed to read receipt records") from exc
        return [
            ReceiptDetailResponse(
                id=receipt.id,
                key=receipt.file_url,
                status=receipt.status,
                extracted_data=receipt.extracted_data,
                created_at=receipt.created_at,
            )
            for receipt in receipts
        ]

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
        # users/ is the current layout; receipts/ holds files stored under older layouts
        return self._client.delete_prefix("users/") + self._client.delete_prefix(
            "receipts/"
        )


_OCR_INSTRUCTIONS = (
    "Transcribe all text on this receipt image exactly as printed, top to bottom. "
    "Put each printed line on its own line and keep numbers, prices and dates as shown. "
    "Do not summarize, translate, fix or add anything. "
    "Return only the transcribed text, with no commentary."
)


def _image_mime_type(image: bytes) -> str:
    # Uploads only allow JPG and PNG for extraction; tell them apart by their first bytes
    return "image/png" if image.startswith(b"\x89PNG") else "image/jpeg"


class OpenAIReceiptTextExtractor(IReceiptTextExtractor):
    """Reads receipt text by sending the image to an OpenAI vision model."""

    def __init__(self, client: OpenAIClient):
        self._model = client.chat_model

    def extract(self, image: bytes) -> list[ExtractedLine]:
        # Send the image inline as a base64 data URL with the transcription instructions
        data_url = (
            f"data:{_image_mime_type(image)};base64,{base64.b64encode(image).decode()}"
        )
        message = HumanMessage(
            content=[
                {"type": "text", "text": _OCR_INSTRUCTIONS},
                {"type": "image_url", "image_url": {"url": data_url}},
            ]
        )
        try:
            result = self._model.invoke([message])
        except Exception as exc:  # LangChain/OpenAI raise many error types
            raise AppError("Failed to read text from image") from exc

        # Split the transcription into non-empty lines
        return [
            ExtractedLine(text=line.strip())
            for line in result.text.splitlines()
            if line.strip()
        ]


_STRUCTURE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You read OCR text from a receipt and extract its fields. "
            "Return the merchant name, the transaction date, "
            "the total amount and the purchased items with their quantities and amounts. "
            "An item's amount is its line total (quantity times unit price), "
            "not the price of a single unit. "
            "The quantity is the number of units bought, as a plain number such as 2. "
            'Use a JSON null (not the text "null") when the receipt does not print '
            "a count of units bought. Never take part of the item's name as its quantity. "
            "Some receipts print each item as one line: an item code (a long number), "
            "the item name, then the amount, for example "
            '"4800016123456 COFFEE 3IN1 TWIN PACK 89.50". '
            "When the item name is too long to fit, the receipt prints the item code and "
            "the amount on the first line and the item name alone on the next line. "
            "The OCR text may also split the code and the amount onto separate lines. "
            'So text such as "4800016123456\\n89.50\\nCOFFEE 3IN1 TWIN PACK" is one '
            "item: the amount 89.50 belongs to the item name on the line after it. "
            "The item code is never an amount, a quantity or part of the item name. "
            "Also return the receipt's currency, chosen only from the allowed currencies "
            "listed below, as its code. Decide in this order: "
            "(1) a currency symbol or code printed next to the amounts in the text; "
            "(2) if the amounts have no symbol, the merchant's location (address, city, "
            "country or phone code). "
            "A symbol such as $ is shared by several currencies, so use the merchant's "
            "location to pick between them. "
            "If neither gives a clear answer, or it points to a currency that is not in "
            "the list, return null for the currency code. Never invent a currency. "
            "In the currency reason, say in one short sentence which clue you used, or that "
            "there was no clue. "
            "Return the transaction date as YYYY-MM-DD with a four-digit year. "
            "Receipts often print dates as MM/DD/YYYY, so 01/15/2025 is 2025-01-15. "
            "If the printed year has two digits, it is in the 2000s (01/15/25 is 2025-01-15). "
            "Every amount must be a plain number such as 45.93: "
            "no currency symbol or code (no $, ₱, PHP, USD), "
            "no thousands separators and no spaces. "
            "Do not return subtotal, tax, cash, change or payment lines as items. "
            "The text may contain OCR mistakes; correct obvious ones. "
            "Do not invent items or amounts that are not in the text.\n\n"
            "Allowed currencies:\n{currencies}",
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

    def structure(
        self, text: str, currencies: list[CurrencyResponse]
    ) -> StructuredReceipt:
        try:
            result = self._chain.invoke(
                {
                    "receipt_text": text,
                    "currencies": "\n".join(
                        f"- {c.currency_code}: {c.currency_name}, symbol {c.currency_symbol}"
                        for c in currencies
                    ),
                }
            )
        except Exception as exc:  # LangChain/OpenAI raise many error types
            raise AppError("Failed to structure receipt text") from exc
        if not isinstance(result, StructuredReceipt):
            raise AppError("Failed to structure receipt text")
        return result
