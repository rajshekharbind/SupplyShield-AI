"""Environment-driven application configuration."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central settings loaded from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "SupplyShield AI"
    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_version: str = "0.1.0"
    api_v1_prefix: str = "/api/v1"
    default_currency: str = "INR"
    demo_mode: bool = True
    cors_origins: str = "http://localhost:3000"

    # Security defaults are strictly for local development/tests.
    jwt_secret_key: str = Field(default="dev-only-change-me-before-production")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Database — defaults to local SQLite so contributors can run tests without Docker.
    database_url_sync: str = "sqlite:///./data/local/supplyshield_dev.sqlite"
    valkey_url: str = "redis://localhost:6379/0"
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883

    # AI / external adapters
    llm_provider: Literal["mock", "ollama", "gemini", "groq"] = "mock"
    weather_mode: Literal["fixture", "live"] = "fixture"
    osrm_mode: Literal["fixture", "local"] = "fixture"

    # Local storage backend (avoids AGPL MinIO in core)
    storage_backend: Literal["local"] = "local"
    local_storage_path: str = "./data/uploads"

    # Logging
    log_level: str = "INFO"
    slow_request_threshold_ms: int = Field(default=1000, ge=0)

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins cleanly."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        """Return True when running against SQLite."""
        return self.database_url_sync.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
