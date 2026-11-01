"""Central configuration with Pydantic-Settings — every option is env-overridable."""
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Paths ---
    data_dir: Path = Field(default=Path("data"), alias="DATA_DIR")

    @property
    def repos_dir(self) -> Path:
        return self.data_dir / "repos"

    @property
    def index_dir(self) -> Path:
        return self.data_dir / "indexes"

    @property
    def jobs_dir(self) -> Path:
        return self.data_dir / "jobs"

    # --- LLM ---
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")
    llm_api_key: str | None = Field(default=None, alias="LLM_API_KEY")
    llm_temperature: float = Field(default=0.2, alias="LLM_TEMPERATURE")
    llm_max_retries: int = Field(default=3, alias="LLM_MAX_RETRIES")
    llm_timeout: int = Field(default=300, alias="LLM_TIMEOUT")

    # --- GitHub ---
    github_token: str | None = Field(default=None, alias="GITHUB_TOKEN")
    history_limit: int = Field(default=300, alias="HISTORY_LIMIT")

    # --- Index & Vector Store ---
    max_chunks: int = Field(default=6000, alias="MAX_CHUNKS")
    use_embeddings: bool = Field(default=True, alias="USE_EMBEDDINGS")
    embed_model: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2", alias="EMBED_MODEL"
    )
    vector_store: Literal["hybrid", "qdrant", "pgvector"] = Field(
        default="hybrid", alias="VECTOR_STORE"
    )
    qdrant_url: str = Field(default="http://localhost:6333", alias="QDRANT_URL")
    qdrant_path: str | None = Field(default=None, alias="QDRANT_PATH")
    qdrant_api_key: str | None = Field(default=None, alias="QDRANT_API_KEY")
    pgvector_url: str | None = Field(default=None, alias="PGVECTOR_URL")

    # --- Crew ---
    parallel_agents: bool = Field(default=False, alias="PARALLEL_AGENTS")

    # --- Security ---
    secret_key: str = Field(
        default="change-me-in-production-use-a-32-byte-random-string", alias="SECRET_KEY"
    )
    allowed_origins: list[str] = Field(
        default=["http://localhost:8000", "http://127.0.0.1:8000"], alias="ALLOWED_ORIGINS"
    )
    # Rate limiting: requests per minute per IP
    rate_limit_analyze: int = Field(default=5, alias="RATE_LIMIT_ANALYZE")
    rate_limit_global: int = Field(default=60, alias="RATE_LIMIT_GLOBAL")
    # Maximum repo URL length to prevent abuse
    max_url_length: int = Field(default=300, alias="MAX_URL_LENGTH")
    # Maximum goal / level length
    max_text_length: int = Field(default=500, alias="MAX_TEXT_LENGTH")
    # Job TTL in seconds (24 h default)
    job_ttl: int = Field(default=86400, alias="JOB_TTL")
    # Whether to enable the /docs endpoint (disable in prod)
    enable_docs: bool = Field(default=True, alias="ENABLE_DOCS")

    # --- Environment ---
    env: Literal["development", "production", "test"] = Field(
        default="development", alias="ENV"
    )

    @field_validator("data_dir", mode="before")
    @classmethod
    def _make_path(cls, v):
        return Path(v)

    def ensure_dirs(self):
        for d in (self.repos_dir, self.index_dir, self.jobs_dir):
            d.mkdir(parents=True, exist_ok=True)

    @property
    def is_production(self) -> bool:
        return self.env == "production"


settings = Settings()
settings.ensure_dirs()

# Backwards-compat aliases used by existing code
DATA_DIR = settings.data_dir
REPOS_DIR = settings.repos_dir
INDEX_DIR = settings.index_dir
JOBS_DIR = settings.jobs_dir
LLM_MODEL = settings.llm_model
LLM_API_KEY = settings.llm_api_key
GITHUB_TOKEN = settings.github_token
HISTORY_LIMIT = settings.history_limit
MAX_CHUNKS = settings.max_chunks
USE_EMBEDDINGS = settings.use_embeddings
EMBED_MODEL = settings.embed_model
PARALLEL_AGENTS = settings.parallel_agents
