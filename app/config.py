from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    NODE_ENV: str = "development"
    PORT: int = 3000
    LOG_LEVEL: str = "INFO"

    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str = "segment_context"
    DB_USER: str = "postgres"
    DB_PASSWORD: str = "password"
    DB_POOL_MAX: int = 20

    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: Optional[str] = None

    GCP_PROJECT_ID: str = "test-project"
    GCP_KEY_FILE: Optional[str] = None
    GCP_REGION: str = "us-central1"
    PUBSUB_TOPIC: str = "user-events"
    PUBSUB_SUBSCRIPTION: str = "user-events-sub"
    PUBSUB_EMULATOR_HOST: Optional[str] = None
    VERTEX_LOCATION: str = "us-central1"
    VERTEX_MODEL: str = "gemini-1.5-flash-001"

    WORKER_CONCURRENCY: int = 5
    WORKER_COOLDOWN_MS: int = 300_000
    WORKER_MIN_EVENTS: int = 5

    RATE_LIMIT_WINDOW_MS: int = 60_000
    RATE_LIMIT_MAX_REQUESTS: int = 500

    DEFAULT_TENANT_ID: str = "dev-tenant"
    MOCK_PUBSUB: bool = False
    USE_MOCK_VERTEX: bool = True
    BIGQUERY_DATASET: Optional[str] = None
    FRONTEND_URL: str = "http://localhost:3001"


@lru_cache
def get_settings() -> Settings:
    return Settings()
