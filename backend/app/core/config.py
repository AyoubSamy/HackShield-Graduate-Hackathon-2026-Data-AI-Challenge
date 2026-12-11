from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "VeriClaim"
    app_env: str = "development"
    log_level: str = "INFO"
    vision_service_url: str = "http://vision-service:8001"
    http_timeout: float = Field(default=10.0, gt=0)
    vision_timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    gemini_api_key: SecretStr | None = None
    gemini_model: str | None = None
    gemini_timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    gemini_max_retries: int = Field(default=1, ge=0, le=1)
    svg_render_timeout_seconds: float = Field(default=10.0, gt=0, le=30, allow_inf_nan=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()
