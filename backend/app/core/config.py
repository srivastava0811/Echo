"""Environment-based application configuration."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Echo backend settings loaded from environment variables or backend/.env."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Echo API"
    app_version: str = "0.2.0"
    app_env: Literal["development", "test", "production"] = "development"
    api_v1_prefix: str = "/api/v1"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    log_level: str = "INFO"

    sqlite_db_path: str = "./data/echo_recordings.db"

    frontend_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:3100",
        "http://127.0.0.1:3100",
    ]
    allowed_demo_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ]
    allowed_execution_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "https://huggingface.co",
        "https://news.ycombinator.com",
        "https://finance.yahoo.com",
    ]
    authorized_extension_ids: Annotated[list[str], NoDecode] = []
    allow_local_extension_origin_in_dev: bool = True

    max_recording_payload_bytes: int = 524_288
    max_recording_events: int = 500

    # Phase 2 AI Provider settings
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash"
    gemini_fallback_models: Annotated[list[str], NoDecode] = [
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
    ]
    ai_request_timeout_seconds: int = 30
    ai_max_retries: int = 2
    ai_max_output_tokens: int = 4096

    # Phase 2 Playwright Browser Execution settings
    playwright_browser: Literal["chromium"] = "chromium"
    playwright_headless: bool = False
    playwright_action_timeout_ms: int = 10000
    playwright_navigation_timeout_ms: int = 15000
    max_concurrent_executions: int = 1

    # Phase 4 Autonomous Monitoring & Scheduling settings
    enable_scheduler: bool = True
    min_external_interval_minutes: int = 15

    @field_validator(
        "frontend_origins",
        "allowed_demo_origins",
        "allowed_execution_origins",
        "authorized_extension_ids",
        "gemini_fallback_models",
        mode="before",
    )
    @classmethod
    def parse_origin_list(cls, value: object) -> list[str]:
        if value is None or value == "":
            return []
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                import json

                loaded = json.loads(stripped)
                return [str(item).strip() for item in loaded if str(item).strip()]
            return [item.strip() for item in stripped.split(",") if item.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        raise ValueError("Origin configuration must be a list or comma-separated string.")

    @property
    def authorized_recording_origins(self) -> list[str]:
        """Recording and execution share explicitly authorized website origins.

        Keep local demo origins separate so public sites retain external schedule limits.
        """
        return list(dict.fromkeys(self.allowed_demo_origins + self.allowed_execution_origins))

    @property
    def resolved_sqlite_path(self) -> Path:
        raw = Path(self.sqlite_db_path)
        if raw.is_absolute():
            return raw
        return (BACKEND_ROOT / raw).resolve()

    @property
    def cors_allow_origins(self) -> list[str]:
        origins = list(self.frontend_origins)
        for ext_id in self.authorized_extension_ids:
            origins.append(f"chrome-extension://{ext_id}")
        return origins

    @property
    def cors_allow_origin_regex(self) -> str | None:
        if (
            self.allow_local_extension_origin_in_dev
            and self.app_env in ("development", "test")
            and self.backend_host in ("127.0.0.1", "localhost")
        ):
            return r"^chrome-extension://[a-p]{32}$"
        return None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
