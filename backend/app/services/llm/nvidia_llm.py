import os
from typing import Optional, AsyncGenerator
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_nvidia_ai_endpoints import ChatNVIDIA

from app.services.llm.base import ChatModel
from app.core.config import settings
from app.core.logging import logger


class LangChainNvidiaChatModel(ChatModel):
    """
    Cloud-accelerated chat model powered by NVIDIA AI Endpoints (ChatNVIDIA).
    Allows fast remote inference when local GPU/CPU compute resources are limited.
    """

    def __init__(
        self,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout_seconds: Optional[float] = None
    ):
        self._model_name = model_name or settings.NVIDIA_LLM_MODEL_NAME
        self._api_key = api_key or settings.NVIDIA_API_KEY or os.environ.get("NVIDIA_API_KEY")
        self._base_url = (base_url or settings.NVIDIA_BASE_URL).rstrip("/")
        self._timeout = timeout_seconds or settings.LOCAL_LLM_TIMEOUT_SECONDS

    @property
    def model_name(self) -> str:
        return self._model_name

    def get_langchain_model(self, temperature: float = 0.1, max_tokens: int = 1024) -> ChatNVIDIA:
        """Returns initialized LangChain ChatNVIDIA instance."""
        api_key = self._api_key or os.environ.get("NVIDIA_API_KEY")
        if not api_key:
            logger.warning("NVIDIA_API_KEY is not configured. Calls to ChatNVIDIA require a valid NVIDIA API Key.")

        kwargs = {
            "model": self._model_name,
            "api_key": api_key,
            "temperature": temperature,
            "max_completion_tokens": max_tokens,
            "timeout": self._timeout
        }
        # Only pass custom base_url if explicitly altered from standard integrate endpoint
        if self._base_url and "integrate.api.nvidia.com" not in self._base_url:
            kwargs["base_url"] = self._base_url

        return ChatNVIDIA(**kwargs)

    async def generate_response(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 1024
    ) -> str:
        if settings.CHAT_MODEL_PROVIDER == "mock":
            return (
                "Based on the official college handbook, undergraduate B.Tech tuition is $4,500 per year. "
                "[^1]"
            )

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ]

        try:
            llm = self.get_langchain_model(temperature=temperature, max_tokens=max_tokens)
            response = await llm.ainvoke(messages)
            return response.content.strip()

        except Exception as e:
            logger.error(f"ChatNVIDIA inference error: {e}")
            raise RuntimeError(
                f"NVIDIA AI Endpoints error: {str(e)}. "
                "Ensure NVIDIA_API_KEY is set in your environment or .env file."
            )

    async def generate_stream(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 1024
    ) -> AsyncGenerator[str, None]:
        if settings.CHAT_MODEL_PROVIDER == "mock":
            yield "Based on the official handbook, admissions require 60% aggregate marks. [^1]"
            return

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ]

        llm = self.get_langchain_model(temperature=temperature, max_tokens=max_tokens)
        async for chunk in llm.astream(messages):
            if chunk.content:
                yield chunk.content
