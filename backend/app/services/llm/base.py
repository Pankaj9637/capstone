from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any, AsyncGenerator


class ChatModel(ABC):
    """Abstract interface for local LLM inference engines."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Model identifier."""
        pass

    @abstractmethod
    async def generate_response(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 1024
    ) -> str:
        """Generate non-streaming complete text response."""
        pass

    @abstractmethod
    async def generate_stream(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 1024
    ) -> AsyncGenerator[str, None]:
        """Generate streaming text tokens."""
        pass
