"""Settings configuration, loaded from environment variables + optional .env file."""

from __future__ import annotations
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    env: str = Field(default="dev", alias="DEI_ENV")
    log_level: str = Field(default="INFO", alias="DEI_LOG_LEVEL")

    # --- Postgres ---
    postgres_host: str = Field(default="127.0.0.1", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    postgres_db: str = Field(default="dei_campus_pulse", alias="POSTGRES_DB")
    postgres_user: str = Field(default="bizpulse", alias="POSTGRES_USER")
    postgres_password: str = Field(default="bizpulse_dev_pass", alias="POSTGRES_PASSWORD")

    # --- Qdrant ---
    qdrant_url: str = Field(default="http://127.0.0.1:6333", alias="QDRANT_URL")
    qdrant_api_key: str | None = Field(default=None, alias="QDRANT_API_KEY")

    # --- Embeddings (Text Embeddings Inference) ---
    embed_base_url: str = Field(default="http://127.0.0.1:8081", alias="EMBED_BASE_URL")
    embed_model: str = Field(default="BAAI/bge-m3", alias="EMBED_MODEL")
    embed_dim: int = Field(default=1024, alias="EMBED_DIM")

    # --- Reranker (Text Embeddings Inference) ---
    rerank_base_url: str = Field(default="http://127.0.0.1:8082", alias="RERANK_BASE_URL")
    rerank_model: str = Field(default="BAAI/bge-reranker-v2-m3", alias="RERANK_MODEL")

    # --- Public LLM (Qwen-14B on Port 8800) ---
    public_llm_base_url: str = Field(default="http://127.0.0.1:8800/v1", alias="PUBLIC_LLM_BASE_URL")
    public_llm_model: str = Field(default="Qwen/Qwen2.5-14B-Instruct", alias="PUBLIC_LLM_MODEL")
    public_llm_api_key: str = Field(default="EMPTY", alias="PUBLIC_LLM_API_KEY")

    # --- Academic/Faculty LLM (Llama-3.3-70B on Port 8801) ---
    academic_llm_base_url: str = Field(default="http://127.0.0.1:8801/v1", alias="ACADEMIC_LLM_BASE_URL")
    academic_llm_model: str = Field(default="meta-llama/Llama-3.3-70B-Instruct", alias="ACADEMIC_LLM_MODEL")
    academic_llm_api_key: str = Field(default="EMPTY", alias="ACADEMIC_LLM_API_KEY")

    # --- Multilingual Granite LLM (Granite-3.0-8B on Port 8803) ---
    granite_llm_base_url: str = Field(default="http://127.0.0.1:8803/v1", alias="GRANITE_LLM_BASE_URL")
    granite_llm_model: str = Field(default="ibm-granite/granite-3.2-8b-instruct", alias="GRANITE_LLM_MODEL")
    granite_llm_api_key: str = Field(default="EMPTY", alias="GRANITE_LLM_API_KEY")

    # --- Security & JWT ---
    jwt_secret: str = Field(
        default="dei-campus-pulse-jwt-super-secret-key-12345-never-share-this!",
        alias="DEI_JWT_SECRET"
    )
    jwt_algorithm: str = Field(default="HS256", alias="DEI_JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(default=120, alias="DEI_ACCESS_TOKEN_EXPIRE_MINUTES")

    @property
    def postgres_dsn(self) -> str:
        # Construct postgres DSN for SQLAlchemy (psycopg2 or psycopg)
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
