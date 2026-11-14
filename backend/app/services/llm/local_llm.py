import langchain
if not hasattr(langchain, "debug"):
    langchain.debug = False
if not hasattr(langchain, "verbose"):
    langchain.verbose = False
if not hasattr(langchain, "llm_cache"):
    langchain.llm_cache = None

from typing import Optional, AsyncGenerator
from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage, HumanMessage
from app.services.llm.base import ChatModel
from app.core.config import settings
from app.core.logging import logger


class LangChainOllamaChatModel(ChatModel):
    """
    Self-hosted local chat inference adapter powered by LangChain ChatOllama
    (default: llama3.2:latest).
    Operates 100% locally with context bounding, streaming, and strict timeouts.
    """

    def __init__(
        self,
        model_name: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout_seconds: Optional[float] = None
    ):
        self._model_name = model_name or settings.LOCAL_LLM_MODEL_NAME
        self._base_url = (base_url or settings.LOCAL_LLM_URL).rstrip("/")
        self._timeout = timeout_seconds or settings.LOCAL_LLM_TIMEOUT_SECONDS
        self._chat_ollama = None

    @property
    def model_name(self) -> str:
        return self._model_name

    def get_langchain_model(self, temperature: float = 0.1, max_tokens: int = 1024) -> ChatOllama:
        """Returns initialized LangChain ChatOllama instance."""
        return ChatOllama(
            model=self._model_name,
            base_url=self._base_url,
            temperature=temperature,
            num_predict=max_tokens,
            timeout=self._timeout
        )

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
            logger.error(f"LangChain ChatOllama inference error: {e}")
            raise RuntimeError(
                f"Local model runtime unreachable at {self._base_url}: {str(e)}. "
                "Ensure 'ollama serve' is running and model weights are downloaded."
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


def get_chat_model() -> ChatModel:
    """Returns the configured ChatModel (Gemini, NVIDIA, or Ollama)."""
    if settings.CHAT_MODEL_PROVIDER == "gemini":
        from app.services.llm.gemini_llm import LangChainGeminiChatModel
        return LangChainGeminiChatModel()
    if settings.CHAT_MODEL_PROVIDER == "nvidia":
        from app.services.llm.nvidia_llm import LangChainNvidiaChatModel
        return LangChainNvidiaChatModel()
    return LangChainOllamaChatModel()


class DynamicChatModelProxy(ChatModel):
    """Dynamic proxy that delegates calls to either Ollama or NVIDIA based on runtime settings."""

    @property
    def model_name(self) -> str:
        return get_chat_model().model_name

    def get_langchain_model(self, model: Optional[str] = None, temperature: float = 0.1, max_tokens: int = 4096):
        chat_m = get_chat_model()
        if hasattr(chat_m, "get_langchain_model"):
            import inspect
            sig = inspect.signature(chat_m.get_langchain_model)
            if "model" in sig.parameters and model:
                return chat_m.get_langchain_model(model=model, temperature=temperature, max_tokens=max_tokens)
            return chat_m.get_langchain_model(temperature=temperature, max_tokens=max_tokens)
        return chat_m.get_langchain_model(temperature=temperature, max_tokens=max_tokens)

    async def generate_response(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 1024
    ) -> str:
        return await get_chat_model().generate_response(
            system_prompt, user_prompt, temperature=temperature, max_tokens=max_tokens
        )

    async def generate_stream(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 1024
    ) -> AsyncGenerator[str, None]:
        async for chunk in get_chat_model().generate_stream(
            system_prompt, user_prompt, temperature=temperature, max_tokens=max_tokens
        ):
            yield chunk


# Global singleton instance (delegates dynamically to Ollama or NVIDIA)
local_chat_model = DynamicChatModelProxy()
