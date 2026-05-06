from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache


class Settings(BaseSettings):
    # Groq LLM
    groq_api_key: str = Field(..., env="GROQ_API_KEY")
    groq_model: str = Field("llama-3.3-70b-versatile", env="GROQ_MODEL")

    # Qdrant
    qdrant_url: str = Field("http://localhost:6333", env="QDRANT_URL")
    qdrant_collection_name: str = Field("omnigraph_docs", env="QDRANT_COLLECTION_NAME")

    # Neo4j
    neo4j_uri: str = Field("bolt://localhost:7687", env="NEO4J_URI")
    neo4j_user: str = Field("neo4j", env="NEO4J_USER")
    neo4j_password: str = Field("omnigraph123", env="NEO4J_PASSWORD")

    # PostgreSQL
    # psycopg (v3) used instead of asyncpg for Python 3.14 compatibility
    postgres_url: str = Field(
        "postgresql+psycopg://admin:omnigraph123@localhost:5432/omnigraph",
        env="POSTGRES_URL",
    )

    # Redis
    redis_url: str = Field("redis://localhost:6379", env="REDIS_URL")

    # LangSmith
    langsmith_api_key: str = Field("", env="LANGSMITH_API_KEY")
    langchain_tracing_v2: str = Field("false", env="LANGCHAIN_TRACING_V2")
    langchain_project: str = Field("omnigraph-ai", env="LANGCHAIN_PROJECT")

    # Tavily web search fallback
    tavily_api_key: str = Field("", env="TAVILY_API_KEY")

    # Embeddings
    embedding_model: str = Field("all-MiniLM-L6-v2", env="EMBEDDING_MODEL")
    embedding_dim: int = 384

    # App
    app_env: str = Field("development", env="APP_ENV")
    log_level: str = Field("INFO", env="LOG_LEVEL")
    cors_origins: list[str] = Field(
        default=["http://localhost:3000"], env="CORS_ORIGINS"
    )

    # Chunking
    chunk_size: int = 512
    chunk_overlap: int = 64

    # CRAG thresholds
    relevance_threshold: float = 0.5
    confidence_threshold: float = 0.7

    # Cost model
    model_path: str = "models/cost_model.pkl"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
