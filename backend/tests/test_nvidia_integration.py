import pytest
from app.core.config import settings
from app.services.llm.nvidia_llm import LangChainNvidiaChatModel
from app.services.embeddings.nvidia_embeddings import LangChainNvidiaEmbeddingService
from app.services.llm.local_llm import local_chat_model, LangChainOllamaChatModel, get_chat_model
from app.services.embeddings.local_embeddings import local_embedding_service, LangChainOllamaEmbeddingService, get_embedding_service


def test_nvidia_chat_model_initialization():
    """Verify ChatNVIDIA adapter initializes with configured model and properties."""
    model = LangChainNvidiaChatModel(
        model_name="meta/llama-3.3-70b-instruct",
        api_key="nvapi-test-key-12345"
    )
    assert model.model_name == "meta/llama-3.3-70b-instruct"
    langchain_instance = model.get_langchain_model(temperature=0.2, max_tokens=512)
    assert langchain_instance.model == "meta/llama-3.3-70b-instruct"
    assert langchain_instance.temperature == 0.2


def test_nvidia_embedding_service_initialization():
    """Verify NVIDIAEmbeddings adapter initializes with 1024 dimensions."""
    service = LangChainNvidiaEmbeddingService(
        model_name="nvidia/nv-embedqa-e5-v5",
        dimension=1024,
        api_key="nvapi-test-key-12345"
    )
    assert service.model_name == "nvidia/nv-embedqa-e5-v5"
    assert service.dimension == 1024
    langchain_instance = service._get_langchain_embeddings()
    assert langchain_instance.model == "nvidia/nv-embedqa-e5-v5"
    assert langchain_instance.dimensions == 1024


def test_dynamic_provider_switching():
    """Verify system dynamically switches between Ollama and ChatNVIDIA without losing local implementation."""
    orig_chat_provider = settings.CHAT_MODEL_PROVIDER
    orig_emb_provider = settings.EMBEDDING_PROVIDER

    try:
        # 1. Default to Ollama
        settings.CHAT_MODEL_PROVIDER = "ollama"
        settings.EMBEDDING_PROVIDER = "ollama"
        assert isinstance(get_chat_model(), LangChainOllamaChatModel)
        assert isinstance(get_embedding_service(), LangChainOllamaEmbeddingService)
        assert local_chat_model.model_name == settings.LOCAL_LLM_MODEL_NAME

        # 2. Switch to NVIDIA
        settings.CHAT_MODEL_PROVIDER = "nvidia"
        settings.EMBEDDING_PROVIDER = "nvidia"
        assert isinstance(get_chat_model(), LangChainNvidiaChatModel)
        assert isinstance(get_embedding_service(), LangChainNvidiaEmbeddingService)
        assert local_chat_model.model_name == settings.NVIDIA_LLM_MODEL_NAME
        assert local_embedding_service.dimension == 2048

        # 3. Switch back to Ollama seamlessly
        settings.CHAT_MODEL_PROVIDER = "ollama"
        settings.EMBEDDING_PROVIDER = "ollama"
        assert isinstance(get_chat_model(), LangChainOllamaChatModel)
        assert isinstance(get_embedding_service(), LangChainOllamaEmbeddingService)
        assert local_chat_model.model_name == settings.LOCAL_LLM_MODEL_NAME

    finally:
        settings.CHAT_MODEL_PROVIDER = orig_chat_provider
        settings.EMBEDDING_PROVIDER = orig_emb_provider


@pytest.mark.asyncio
async def test_nvidia_mock_generate_response():
    """Verify fallback and mock generation works when provider is in test mode."""
    orig_provider = settings.CHAT_MODEL_PROVIDER
    try:
        settings.CHAT_MODEL_PROVIDER = "mock"
        model = LangChainNvidiaChatModel()
        res = await model.generate_response(
            system_prompt="Test system",
            user_prompt="What is tuition?"
        )
        assert len(res) > 0
        assert "[^1]" in res
    finally:
        settings.CHAT_MODEL_PROVIDER = orig_provider
