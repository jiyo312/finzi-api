from abc import ABC, abstractmethod

from langchain.tools import BaseTool

from .schemas import ChatResponse


class IAgent(ABC):
    """Contract for an LLM agent that answers a question and may call tools to do it."""

    @abstractmethod
    def ask(
        self, system_prompt: str, question: str, tools: list[BaseTool]
    ) -> ChatResponse:
        """Answer one question.

        Args:
            system_prompt: Instructions for the model.
            question: The user's question.
            tools: The tools the model may call while answering.

        Returns:
            The answer as plain text, with an optional table or chart.

        Raises:
            BadGatewayError: If the model could not be reached or gave no answer.
        """
