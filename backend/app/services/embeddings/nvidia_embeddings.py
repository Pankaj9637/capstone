import os
import hashlib
import numpy as np
from typing import List, Optional
from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings

from app.services.embeddings.base import EmbeddingModel
from app.core.config import settings
from app.core.logging import logger


class LangChainNvidiaEmbeddingService(EmbeddingModel):
    """
    NVIDIA AI Endpoints embedding adapter (NVIDIAEmbeddings).
    Fast remote vector embeddings for systems without local GPU/CPU compute resources.
    Default: nvidia/nv-embedqa-e5-v5 (1024 dimensions).
    """

    def __init__(
        self,
        model_name: Optional[str] = None,
        dimension: Optional[int] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None
    ):
        self._model_name = model_name or settings.NVIDIA_EMBEDDING_MODEL_NAME
        default_dim = 2048 if "nemotron" in self._model_name.lower() else settings.EMBEDDING_DIMENSION
        self._dimension = dimension or default_dim
        self._api_key = api_key or settings.NVIDIA_API_KEY or os.environ.get("NVIDIA_API_KEY")
        self._base_url = (base_url or settings.NVIDIA_BASE_URL).rstrip("/")
        self._embeddings = None

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def model_name(self) -> str:
        return self._model_name

    def _get_langchain_embeddings(self) -> NVIDIAEmbeddings:
        if self._embeddings is None:
            api_key = self._api_key or os.environ.get("NVIDIA_API_KEY")
            if not api_key:
                logger.warning("NVIDIA_API_KEY is not configured for NVIDIAEmbeddings.")

            kwargs = {
                "model": self._model_name,
                "api_key": api_key,
                "dimensions": self._dimension
            }
            if self._base_url and "integrate.api.nvidia.com" not in self._base_url:
                kwargs["base_url"] = self._base_url

            self._embeddings = NVIDIAEmbeddings(**kwargs)
        return self._embeddings

    def _deterministic_pseudo_embedding(self, text: str) -> List[float]:
        """Generates reproducible unit-normalized pseudo vectors for isolated testing."""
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
            logger.warning(f"NVIDIAEmbeddings call failed: {e}. Falling back to deterministic vectors.")
            return [self._deterministic_pseudo_embedding(t) for t in texts]

    def embed_query(self, query: str) -> List[float]:
        if settings.EMBEDDING_PROVIDER == "mock":
            return self._deterministic_pseudo_embedding(query)

        try:
            emb_model = self._get_langchain_embeddings()
            return emb_model.embed_query(query)
        except Exception as e:
            logger.warning(f"NVIDIAEmbeddings query failed: {e}. Falling back to deterministic vector.")
            return self._deterministic_pseudo_embedding(query)
