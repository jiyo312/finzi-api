from langchain.agents import create_agent
from langchain.messages import HumanMessage
from langchain.tools import BaseTool

from finzi_api.core.errors import BadGatewayError
from finzi_api.infrastructure.llm.OpenAIClient import OpenAIClient

from .interfaces import IAgent
from .schemas import ChatResponse


class OpenAIAgent(IAgent):
    """Answers questions with a LangChain agent on a ``ChatOpenAI`` model."""

    def __init__(self, client: OpenAIClient):
        self._model = client.chat_model

    def ask(
        self, system_prompt: str, question: str, tools: list[BaseTool]
    ) -> ChatResponse:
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
            result = agent.invoke({"messages": [HumanMessage(question)]})
        except Exception as exc:  # LangChain/OpenAI raise many error types
            raise BadGatewayError("Failed to get an answer") from exc
        response = result.get("structured_response")
        if not isinstance(response, ChatResponse):
            raise BadGatewayError("Failed to get an answer")
        return response
