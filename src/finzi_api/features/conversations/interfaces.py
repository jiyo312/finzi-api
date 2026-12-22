import uuid
import uuid
from abc import ABC, abstractmethod

from langchain.messages import AnyMessage
from langchain.tools import BaseTool

from .schemas import AgentAnswer, ConversationResponse, StoredMessage


class IAgent(ABC):
    """Contract for an LLM agent that answers a question and may call tools to do it."""

    @abstractmethod
    def ask(
        self, system_prompt: str, messages: list[AnyMessage], tools: list[BaseTool]
    ) -> AgentAnswer:
        """Answer the last message of a conversation.

        Args:
            system_prompt: Instructions for the model.
            messages: The conversation so far, oldest first, ending with the user's
                question.
            tools: The tools the model may call while answering.

        Returns:
            The answer as plain text with an optional table or chart, and the messages
            the agent added to the conversation.

        Raises:
            BadGatewayError: If the model could not be reached or gave no answer.
        """


class IPdfRenderer(ABC):
    """Contract for turning HTML into a PDF."""

    @abstractmethod
    def render(self, html: str) -> bytes:
        """Render an HTML document as PDF bytes. It never loads external resources.

        Raises:
            AppError: If the PDF could not be made.
        """


class IEmailSender(ABC):
    """Contract for sending a plain text email from the app's own address."""

    @abstractmethod
    def send(self, recipient: str, subject: str, body: str) -> None:
        """Send one email.

        Raises:
            ServiceUnavailableError: If email isn't set up on this server.
            BadGatewayError: If the mail server refused or could not be reached.
        """


class IConversationFileStore(ABC):
    """Contract for the files of a conversation. Callers pass the owner's user id, and the
    store keeps each file under that user and conversation."""

    @abstractmethod
    def save(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID, filename: str, data: bytes
    ) -> None:
        """Store a PDF, replacing one with the same name.

        Raises:
            ValueError: If the filename isn't a valid one (see files.py).
            BadGatewayError: If the file could not be stored.
        """

    @abstractmethod
    def read(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID, filename: str
    ) -> bytes | None:
        """Read a file, or None if there is no file with this name.

        Raises:
            ValueError: If the filename isn't a valid one (see files.py).
            BadGatewayError: If the file could not be read.
        """

    @abstractmethod
    def delete_all(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> None:
        """Delete every file of the conversation.

        Raises:
            BadGatewayError: If the files could not be deleted.
        """


class IConversationRepository(ABC):
    """Contract for persisting conversations."""

    @abstractmethod
    def create(self, conversation: ConversationResponse, user_id: uuid.UUID) -> None:
        """Insert a conversation owned by the user.

        Raises:
            AppError: If the conversation could not be saved.
        """

    @abstractmethod
    def rename(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID, title: str
    ) -> bool:
        """Change the title of the user's conversation.

        Returns:
            False if the conversation doesn't exist or isn't the user's.

        Raises:
            AppError: If the title could not be saved.
        """

    @abstractmethod
    def delete(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> bool:
        """Delete the user's conversation together with its messages.

        Returns:
            False if the conversation doesn't exist or isn't the user's.

        Raises:
            AppError: If the conversation could not be deleted.
        """

    @abstractmethod
    def list_all(self, user_id: uuid.UUID) -> list[ConversationResponse]:
        """Read all the user's conversations.

        Args:
            user_id: Id of the user whose conversations are read.

        Returns:
            The conversations, empty if the user has none.

        Raises:
            AppError: If the conversations could not be read.
        """

    @abstractmethod
    def belongs_to(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> bool:
        """Say whether the conversation exists and belongs to the user.

        Raises:
            AppError: If the conversation could not be read.
        """

    @abstractmethod
    def add_message(self, conversation_id: uuid.UUID, message: StoredMessage) -> None:
        """Append a message to the end of the conversation, in one commit.

        Raises:
            ConflictError: If another message took the same position at the same time.
            AppError: If the message could not be saved.
        """

    @abstractmethod
    def list_messages(self, conversation_id: uuid.UUID) -> list[StoredMessage]:
        """Read every message of the conversation, oldest first.

        Raises:
            AppError: If the messages could not be read.
        """
