from functools import lru_cache
from typing import Annotated, Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    project_name: str = "Frig0 API"
    environment: Literal["dev", "test", "prod"] = "dev"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+asyncpg://frig0:frig0@localhost:5432/frig0"
    # Serve in-memory fake data instead of the database (front-end dev/tests, see app/fake).
    fake_data: bool = False
    redis_url: str = "redis://localhost:6379/0"

    cors_origins: Annotated[list[str], NoDecode] = []

    expiry_warning_days: int = 2

    # Receipt OCR (app/ocr): any OpenAI-compatible endpoint. Gemini for dev, Scaleway later.
    # Same variable names as in app/ocr/README_OCR.md. Free Gemini keys: team receipts only.
    ocr_llm_api_key: str | None = None
    ocr_llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    ocr_text_model: str = "gemini-2.5-flash"
    ocr_vision_model: str = "gemini-2.5-flash"
    ocr_vision_mode: Literal["two_step", "single_call"] = "two_step"
    ocr_timeout_s: float = 60.0

    # Observability (SCRUM-64)
    log_level: str = "INFO"
    log_format: Literal["json", "text"] = "json"
    sentry_dsn: str | None = None  # Sentry (EU) or GlitchTip; empty = no error reporting
    release: str | None = None  # e.g. the git commit, set at deployment

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @model_validator(mode="after")
    def no_fake_data_in_prod(self) -> "Settings":
        if self.fake_data and self.environment == "prod":
            raise ValueError("FAKE_DATA must not be enabled in prod")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
