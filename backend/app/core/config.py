from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Settings come from the environment first, then the repo-root .env (for host-side runs).
_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ROOT_ENV, extra="ignore")

    app_name: str = "Perinatal Zone Monitoring API"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://perinatal:perinatal_dev_only@localhost:5433/perinatal"
    redis_url: str = "redis://localhost:6380/0"

    minio_endpoint: str = "localhost:9100"
    minio_access_key: str = "perinatal"
    minio_secret_key: str = "perinatal_dev_only"
    minio_bucket: str = "perinatal-documents"

    cors_origins: str = "http://localhost:3000"

    # Clinic-local time; used for "today" and pregnancy-week arithmetic.
    timezone: str = "Asia/Tashkent"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
