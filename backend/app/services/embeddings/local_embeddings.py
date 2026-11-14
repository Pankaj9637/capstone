import hashlib
import numpy as np
from typing import List, Optional
from langchain_ollama import OllamaEmbeddings
from app.services.embeddings.base import EmbeddingModel
from app.core.config import settings
from app.core.logging import logger


class LangChainOllamaEmbeddingService(EmbeddingModel):
    """
    Self-hosted embedding engine powered by LangChain OllamaEmbeddings
    (mxbai-embed-large:latest, 1024 dimensions).
    Runs 100% locally with zero external API fees.
    """

    def __init__(self, model_name: Optional[str] = None, dimension: Optional[int] = None):
        self._model_name = model_name or settings.EMBEDDING_MODEL_NAME
        self._dimension = dimension or settings.EMBEDDING_DIMENSION
        self._ollama_url = settings.LOCAL_LLM_URL.rstrip("/")
        self._embeddings = None

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def model_name(self) -> str:
        return self._model_name

    def _get_langchain_embeddings(self) -> OllamaEmbeddings:
        if self._embeddings is None:
            self._embeddings = OllamaEmbeddings(
                model=self._model_name,
                base_url=self._ollama_url
            )
        return self._embeddings

    def _deterministic_pseudo_embedding(self, text: str) -> List[float]:
        """Generates reproducible unit-normalized pseudo vectors for isolated unit tests."""
        seed = int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed)
        vec = rng.standard_normal(self._dimension)
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec.tolist()

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        if settings.EMBEDDING_PROVIDER == "mock":
            return [self._deterministic_pseudo_embedding(t) for t in texts]

        try:
            emb_model = self._get_langchain_embeddings()
            return emb_model.embed_documents(texts)
        except Exception as e:
            logger.warning(f"LangChain OllamaEmbeddings call failed: {e}. Falling back to deterministic vectors.")
            return [self._deterministic_pseudo_embedding(t) for t in texts]

    def embed_query(self, query: str) -> List[float]:
        if settings.EMBEDDING_PROVIDER == "mock":
            return self._deterministic_pseudo_embedding(query)

        try:
            emb_model = self._get_langchain_embeddings()
            return emb_model.embed_query(query)
        except Exception as e:
            logger.warning(f"LangChain OllamaEmbeddings query failed: {e}. Falling back to deterministic vector.")
            return self._deterministic_pseudo_embedding(query)


def get_embedding_service() -> EmbeddingModel:
    """Returns the configured EmbeddingModel (Ollama or NVIDIA)."""
    if settings.EMBEDDING_PROVIDER == "nvidia":
        from app.services.embeddings.nvidia_embeddings import LangChainNvidiaEmbeddingService
        return LangChainNvidiaEmbeddingService()
    return LangChainOllamaEmbeddingService()


class DynamicEmbeddingServiceProxy(EmbeddingModel):
    """Dynamic proxy delegating embedding calls to Ollama or NVIDIA based on settings."""

    @property
    def dimension(self) -> int:
        return get_embedding_service().dimension

    @property
    def model_name(self) -> str:
        return get_embedding_service().model_name

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        return get_embedding_service().embed_texts(texts)

    def embed_query(self, query: str) -> List[float]:
        return get_embedding_service().embed_query(query)


# Global singleton instance (delegates dynamically to Ollama or NVIDIA)
local_embedding_service = DynamicEmbeddingServiceProxy()
