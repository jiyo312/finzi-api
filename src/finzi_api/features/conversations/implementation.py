import asyncio
import io
import logging
import uuid
from collections.abc import Callable

import uuid

from langchain.agents import create_agent
from langchain.messages import AnyMessage
from langchain.tools import BaseTool

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from finzi_api.core.errors import AppError, BadGatewayError, ConflictError
from finzi_api.infrastructure.email.GmailClient import GmailClient
from finzi_api.infrastructure.llm.OpenAIClient import OpenAIClient
from finzi_api.infrastructure.storage.S3Client import S3Client

from .files import is_valid_filename
from .interfaces import (
    IAgent,
    IConversationFileStore,
    IConversationRepository,
    IEmailSender,
    IPdfRenderer,
)
from .models import Conversation, Message
from .schemas import AgentAnswer, ChatResponse, ConversationResponse, StoredMessage

logger = logging.getLogger(__name__)


class OpenAIAgent(IAgent):
    """Answers questions with a LangChain agent on a ``ChatOpenAI`` model."""

    def __init__(self, client: OpenAIClient):
        self._model = client.chat_model

    def ask(
        self, system_prompt: str, messages: list[AnyMessage], tools: list[BaseTool]
    ) -> AgentAnswer:
        # Built per call, because the tools are built per request for the signed-in user.
        # response_format makes the model's final answer match ChatResponse, which
        # LangChain parses and validates.
        agent = create_agent(
            model=self._model,
            tools=tools,
            system_prompt=system_prompt,
            response_format=ChatResponse,
        )
        try:
            result = agent.invoke({"messages": messages})
        except Exception as exc:  # LangChain/OpenAI raise many error types
            raise BadGatewayError("Failed to get an answer") from exc
        response = result.get("structured_response")
        if not isinstance(response, ChatResponse):
            raise BadGatewayError("Failed to get an answer")
        # The result starts with the messages that were passed in
        return AgentAnswer(
            response=response, messages=result["messages"][len(messages) :]
        )


class PostgresConversationRepository(IConversationRepository):
    """Stores conversations in the Postgres ``conversations`` table."""

    def __init__(self, session: Session):
        self._session = session

    def create(self, conversation: ConversationResponse, user_id: uuid.UUID) -> None:
        row = Conversation(
            id=conversation.id, user_id=user_id, title=conversation.title
        )
        try:
            self._session.add(row)
            self._session.commit()
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to save conversation") from exc

    def _find(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> Conversation | None:
        # The user's conversation, or None if there is none with that id
        return self._session.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id, Conversation.user_id == user_id
            )
        )

    def rename(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID, title: str
    ) -> bool:
        try:
            row = self._find(user_id, conversation_id)
            if row is None:
                return False
            row.title = title
            self._session.commit()
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to rename conversation") from exc
        return True

    def delete(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> bool:
        try:
            row = self._find(user_id, conversation_id)
            if row is None:
                return False
            # The messages are removed by the database (ON DELETE CASCADE)
            self._session.delete(row)
            self._session.commit()
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to delete conversation") from exc
        return True

    def list_all(self, user_id: uuid.UUID) -> list[ConversationResponse]:
        # Only the user's conversations. The table has no timestamp yet, so the id
        # gives a stable order.
        statement = (
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.id)
        )
        try:
            rows = self._session.scalars(statement).all()
        except SQLAlchemyError as exc:
            raise AppError("Failed to read conversations") from exc
        return [ConversationResponse(id=row.id, title=row.title) for row in rows]

    def belongs_to(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> bool:
        statement = select(Conversation.id).where(
            Conversation.id == conversation_id, Conversation.user_id == user_id
        )
        try:
            return self._session.scalar(statement) is not None
        except SQLAlchemyError as exc:
            raise AppError("Failed to read conversation") from exc

    def add_message(self, conversation_id: uuid.UUID, message: StoredMessage) -> None:
        try:
            # The next position in the conversation. If two requests pick the same one,
            # the unique constraint rejects the second.
            sequence = (
                self._session.scalar(
                    select(func.coalesce(func.max(Message.sequence), 0)).where(
                        Message.conversation_id == conversation_id
                    )
                )
                or 0
            ) + 1
            self._session.add(
                Message(
                    id=uuid.uuid4(),
                    conversation_id=conversation_id,
                    sequence=sequence,
                    role=message.role,
                    content=message.content,
                    tool_call_id=message.tool_call_id,
                    tool_name=message.tool_name,
                    tool_calls=message.tool_calls,
                )
            )
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError("The conversation changed, try again") from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise AppError("Failed to save message") from exc

    def list_messages(self, conversation_id: uuid.UUID) -> list[StoredMessage]:
        statement = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.sequence)
        )
        try:
            rows = self._session.scalars(statement).all()
        except SQLAlchemyError as exc:
            raise AppError("Failed to read messages") from exc
        return [
            StoredMessage(
                id=row.id,
                created_at=row.created_at,
                role=row.role,  # type: ignore[arg-type]
                content=row.content,
                tool_call_id=row.tool_call_id,
                tool_name=row.tool_name,
                tool_calls=row.tool_calls,
            )
            for row in rows
        ]


class WeasyPrintRenderer(IPdfRenderer):
    """Renders HTML to PDF with WeasyPrint."""

    def render(self, html: str) -> bytes:
        try:
            # Imported here because WeasyPrint needs system libraries (Pango); without
            # them only creating a PDF fails, not the whole API
            from weasyprint import HTML, URLFetcher

            # The HTML is written by the model. Only inline data: URLs may load, so it
            # can't fetch web pages, internal addresses or files on this machine.
            fetcher = URLFetcher(allowed_protocols=["data"])
            return HTML(string=html, url_fetcher=fetcher).write_pdf()
        except Exception as exc:  # WeasyPrint raises many error types
            logger.exception("Could not render the PDF")
            raise AppError("Failed to create PDF") from exc


class S3ConversationFileStore(IConversationFileStore):
    """Keeps conversation files in S3 under users/<user_id>/conversation/<id>/."""

    def __init__(self, get_client: Callable[[], S3Client]):
        # The client is looked up when used, so the API still starts without a bucket
        self._get_client = get_client

    @staticmethod
    def _prefix(user_id: uuid.UUID, conversation_id: uuid.UUID) -> str:
        return f"users/{user_id}/conversation/{conversation_id}/"

    def _key(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID, filename: str
    ) -> str:
        # Checked again here, so no caller can build a key that leaves the folder
        if not is_valid_filename(filename):
            raise ValueError(f"Invalid file name: {filename!r}")
        return self._prefix(user_id, conversation_id) + filename

    def save(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID, filename: str, data: bytes
    ) -> None:
        key = self._key(user_id, conversation_id, filename)
        self._get_client().upload(key, io.BytesIO(data), "application/pdf")

    def read(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID, filename: str
    ) -> bytes | None:
        key = self._key(user_id, conversation_id, filename)
        return self._get_client().download_if_exists(key)

    def delete_all(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> None:
        self._get_client().delete_prefix(self._prefix(user_id, conversation_id))


class GmailEmailSender(IEmailSender):
    """Sends email from the Gmail account set in GMAIL_ADDRESS."""

    def __init__(self, get_client: Callable[[], GmailClient]):
        # Looked up when used, so the API still starts without Gmail settings
        self._get_client = get_client

    def send(self, recipient: str, subject: str, body: str) -> None:
        # The agent runs in a worker thread with no event loop of its own, so the async
        # client can run to completion here
        asyncio.run(self._get_client().send(recipient, subject, body))
