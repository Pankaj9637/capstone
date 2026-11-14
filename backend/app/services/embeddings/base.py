from abc import ABC, abstractmethod
from typing import List


class EmbeddingModel(ABC):
    """Abstract interface for dense embedding generation models."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Vector dimensionality (e.g. 384)."""
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Model identifier."""
        pass

    @abstractmethod
    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate normalized dense embeddings for a batch of text strings."""
        pass

    @abstractmethod
    def embed_query(self, query: str) -> List[float]:
        """Generate a normalized dense embedding for a single query."""
        pass
