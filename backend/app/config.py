from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # LLM
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"

    # Embeddings
    embedding_provider: str = "openai"
    embedding_model: str = "text-embedding-3-large"
    embedding_dimension: int = 1024
    ollama_embedding_model: str = "bge-m3"
    embedding_batch_size: int = 32
    embedding_cache_ttl: int = 86400

    # Qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""

    # Database
    database_url: str = "postgresql+asyncpg://cognira:cognira@localhost:5432/cognira"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # RAG Pipeline
    chunk_size: int = 512
    chunk_overlap: int = 64
    retrieval_top_k: int = 20
    rerank_top_n: int = 5
    similarity_threshold: float = 0.3
    mmr_lambda: float = 0.5
    parent_chunk_size: int = 1500

    # Application
    secret_key: str = "change-me-in-production"
    cors_origins: str = "http://localhost:3000"
    upload_dir: str = "./uploads"
    max_upload_size_mb: int = 50


settings = Settings()
