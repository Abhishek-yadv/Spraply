import logging
import secrets

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "spraply API"
    app_description: str = "FastAPI backend for spraply"
    app_version: str = "1.0.0"
    secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(64))
    algorithm: str = "HS256"
    access_token_lifetime_minutes: int = 5
    refresh_token_lifetime_days: int = 30

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/spraply"
    auto_create_tables: bool = False

    frontend_url: str = "http://localhost:5173"
    is_enterprise_mode_active: bool = False
    is_login_active: bool = True
    is_signup_active: bool = True
    is_github_login_active: bool = True
    is_google_login_active: bool = True
    github_client_id: str = ""
    google_client_id: str = ""
    google_analytics_id: str = ""

    max_crawl_concurrency: int = 16
    mcp_server: str = ""
    api_version: str = "1.0.0"
    policy_url: str = ""
    terms_url: str = ""

    @model_validator(mode="after")
    def validate_secret_key(self) -> "Settings":
        if self.secret_key.strip() in {"", "change-me"}:
            self.secret_key = secrets.token_urlsafe(64)
            logger.warning(
                "SECRET_KEY was missing or insecure; generated a temporary key for this process. "
                "Configure SECRET_KEY explicitly to keep tokens valid across restarts."
            )
        return self


settings = Settings()
