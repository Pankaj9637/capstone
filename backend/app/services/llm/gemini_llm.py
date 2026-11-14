from typing import Optional, AsyncGenerator, List, Union
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from app.services.llm.base import ChatModel
from app.core.config import settings
from app.core.logging import logger


class LangChainGeminiChatModel(ChatModel):
    """
    Cloud-accelerated LLM inference adapter powered by Google Gemini API
    via langchain_google_genai (e.g. gemini-3.5-flash or gemini-3-flash-preview).
    Includes automatic multi-model fallback to protect against per-model free tier rate limits.
    """

    FALLBACK_MODELS = ["gemini-3.5-flash", "gemini-3-flash-preview", "gemini-3.1-flash-lite-preview", "gemini-2.5-flash"]

    def __init__(
        self,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None
    ):
        self._model_name = model_name or getattr(settings, "GEMINI_LLM_MODEL_NAME", "gemini-3.5-flash")
        self._api_key = api_key or getattr(settings, "GEMINI_API_KEY", None)

    @property
    def model_name(self) -> str:
        return self._model_name

    def get_langchain_model(self, model: Optional[str] = None, temperature: float = 0.1, max_tokens: int = 4096) -> ChatGoogleGenerativeAI:
        return ChatGoogleGenerativeAI(
            model=model or self._model_name,
            google_api_key=self._api_key,
            temperature=temperature,
            max_output_tokens=max_tokens
        )

    def _extract_text(self, content: Union[str, List[any]]) -> str:
        """Safely extracts clean string content across string or dict/list return formats."""
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, str):
                    parts.append(item)
                elif isinstance(item, dict) and "text" in item:
                    parts.append(item["text"])
                elif hasattr(item, "text"):
                    parts.append(getattr(item, "text"))
                else:
                    parts.append(str(item))
            return "".join(parts).strip()
        return str(content).strip()

    async def generate_response(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 4096
    ) -> str:
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ]
        models_to_try = [self._model_name] + [m for m in self.FALLBACK_MODELS if m != self._model_name]
        last_error = None

        for m in models_to_try:
            try:
                llm = self.get_langchain_model(model=m, temperature=temperature, max_tokens=max_tokens)
                response = await llm.ainvoke(messages)
                return self._extract_text(response.content)
            except Exception as e:
                logger.warning(f"Gemini model '{m}' failed ({e}), falling back to next available model...")
                last_error = e

        raise last_error or RuntimeError("All Gemini models failed")

    async def generate_stream(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 4096
    ) -> AsyncGenerator[str, None]:
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ]
        llm = self.get_langchain_model(temperature=temperature, max_tokens=max_tokens)
        async for chunk in llm.astream(messages):
            text = self._extract_text(chunk.content)
            if text:
                yield text
