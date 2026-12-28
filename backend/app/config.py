from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # LLM
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o"
    openai_api_key: str = ""
    openai_base_url: str = ""  # vLLM, LM Studio and other servers with an OpenAI style /v1 API
    anthropic_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    ollama_context: int = 8192  # tokens, Ollama silently cuts longer prompts

    # Embeddings
    embedding_provider: str = "openai"
    embedding_base_url: str = ""  # only when it differs from openai_base_url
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
    compare_max_tokens: int = 3000
    parent_chunk_size: int = 1500
    rerank_model: str = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"  # multilingual
    ocr_languages: str = "eng+fra+ara"

    # Application
    public_url: str = "http://localhost:3000"  # used in links, https also secures the cookie
    session_days: int = 30
    invite_days: int = 7
    cors_origins: str = "http://localhost:3000"
    upload_dir: str = "./uploads"
    max_upload_size_mb: int = 50


settings = Settings()
