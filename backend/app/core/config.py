import os
import secrets
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Project metadata
    PROJECT_NAME: str = "College RAG Chatbot Platform"
    VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = Field(default="development")
    DEBUG: bool = Field(default=False)

    # Server configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    PUBLIC_URL: str = "http://localhost:8000"
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:8000",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8000",
        "https://chat.college.edu",
        "https://www.college.edu"
    ]

    # Database configuration
    # Default to local postgresql or sqlite fallback if postgres not configured
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/college_rag"
    )
    SQL_DEBUG: bool = False
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # Authentication & Cryptography
    SECRET_KEY: str = Field(
        default="replace-this-with-a-secure-256-bit-random-secret-key-in-production-32chars"
    )
    PII_ENCRYPTION_KEY: str = Field(
        default="MDEyMzQ1Njc4OTAxMjM0NTY3ODkwMTIzNDU2Nzg5MDE="  # Base64 32 bytes for Fernet
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12  # 12 hours
    VISITOR_SESSION_EXPIRE_DAYS: int = 30

    # Local AI Model Configuration (Ollama for LLM & Embedding)
    CHAT_MODEL_PROVIDER: str = "ollama"  # "ollama", "nvidia", "local", "transformers", "mock"
    LOCAL_LLM_URL: str = "http://127.0.0.1:11434"  # Local Ollama endpoint
    LOCAL_LLM_MODEL_NAME: str = "llama3.2:latest"
    LOCAL_LLM_TIMEOUT_SECONDS: float = 120.0
    LOCAL_LLM_MAX_TOKENS: int = 4096
    LOCAL_LLM_TEMPERATURE: float = 0.1

    # NVIDIA AI Endpoints (Fast Cloud Acceleration option when local compute is constrained)
    NVIDIA_API_KEY: Optional[str] = None
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    NVIDIA_LLM_MODEL_NAME: str = "minimaxai/minimax-m3.1-flash"
    NVIDIA_EMBEDDING_MODEL_NAME: str = "nvidia/nemotron-3-embed-1b"

    # Google Gemini AI Configuration
    GEMINI_API_KEY: Optional[str] = "AIzaSyAUFLO0lD_JLmb6dNG9xIpcyTPytAimSek"
    GEMINI_LLM_MODEL_NAME: str = "gemini-3.5-flash"

    # Embedding Model Configuration (Ollama mxbai-embed-large or NVIDIA)
    EMBEDDING_PROVIDER: str = "ollama"  # "ollama", "nvidia", "sentence-transformers", "mock"
    EMBEDDING_MODEL_NAME: str = "mxbai-embed-large:latest"
    EMBEDDING_DIMENSION: int = 1024
    EMBEDDING_BATCH_SIZE: int = 32

    # RAG & Retrieval Parameters
    RETRIEVAL_TOP_K: int = 30
    FINAL_EVIDENCE_COUNT: int = 7
    RRF_K_PARAMETER: int = 60
    RERANKER_ENABLED: bool = True
    RERANKER_PROVIDER: str = "flashrank"  # "flashrank", "sentence-transformers", "none"
    RERANKER_MODEL_NAME: str = "ms-marco-TinyBERT-L-2-v2"
    RERANKER_CANDIDATE_COUNT: int = 30
    CHUNK_SIZE_TOKENS: int = 400
    CHUNK_OVERLAP_TOKENS: int = 60

    # Docling & Document Processing Limits
    MAX_UPLOAD_SIZE_MB: int = 25
    MAX_DOCUMENT_PAGES: int = 200
    DOCLING_PARSING_TIMEOUT_SECONDS: int = 180
    DOCLING_ENABLE_OCR: bool = False  # Disabled by default for lightweight CPU efficiency
    UPLOAD_STORAGE_DIR: str = "./storage/uploads"

    # Website Crawler Configuration
    CRAWLER_DEFAULT_RATE_LIMIT_RPS: float = 2.0
    CRAWLER_MAX_REDIRECTS: int = 5
    CRAWLER_TIMEOUT_SECONDS: int = 20
    CRAWLER_MAX_PAGES_PER_RUN: int = 150
    CRAWLER_USER_AGENT: str = "CollegeRAG-Bot/1.0 (+https://chat.college.edu/bot-info)"

    # Rate Limiting
    RATE_LIMIT_VISITOR_PER_MINUTE: int = 30
    RATE_LIMIT_ADMIN_PER_MINUTE: int = 120


settings = Settings()
