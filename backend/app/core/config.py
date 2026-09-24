from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Settings come from the environment first, then the repo-root .env (for host-side runs).
_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"
DEV_JWT_SECRET = "dev-only-insecure-jwt-secret-change-me-0123456789"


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

    # Auth (design §11). The default secret is refused outside development.
    jwt_secret: str = DEV_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 30
    invite_code_days: int = 7
    login_attempts_per_minute: int = 5

    # Background jobs (design §10): OCR, LLM explanation, push + reminders.
    queue_name: str = "perinatal"
    red_reminder_minutes: int = 30  # design E7

    # LLM explanation (design §7 stage 4). Unset key => the job is skipped and logged;
    # zones never depend on it.
    openai_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"
    transcription_model: str = "gpt-4o-mini-transcribe"
    # Set only for models that support reasoning effort. gpt-4o-mini does not need it.
    llm_effort: str | None = None

    # VoiceLab (api.voicelab.uz) speech. Unset key => voice input and read-aloud are
    # skipped and logged; nothing clinical depends on them.
    voicelab_api_key: str | None = None
    voicelab_language: str = "uz"
    voicelab_voice_id: str = "voice_01J9NEUTRAL0000000000000001"  # Gulnoza, system voice
    voicelab_speed: float = 1.0

    # OCR is off for now (team decision 2026-09-19): the doctor reads and compares the
    # photos himself. The worker job stays; setting this True re-enables it for new uploads.
    ocr_enabled: bool = False

    # Firebase Cloud Messaging service-account JSON. Unset => pushes are logged, not sent.
    fcm_credentials_file: str | None = None

    # Clinic-local time; used for "today" and pregnancy-week arithmetic.
    timezone: str = "Asia/Tashkent"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def _no_dev_secret_outside_development(self) -> "Settings":
        if self.app_env != "development" and self.jwt_secret == DEV_JWT_SECRET:
            raise ValueError("JWT_SECRET must be set outside development")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
