"""Typed configuration loaded from environment variables."""
from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

WORKSPACE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Message Service runtime settings."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "message-service"
    environment: str = "development"
    log_level: str = "INFO"
    db_mode: str = "sqlite"
    sqlite_db_path: str = str(WORKSPACE_DIR / "data" / "messages.db")
    oracle_user: str = "MESSAGE_SERVICE_USER"
    oracle_password: str = Field(default="ChangeMe_Msg#2026", min_length=6)
    oracle_dsn: str = "localhost:1521/ORCLPDB1"
    oracle_pool_min: int = 2
    oracle_pool_max: int = 10
    oracle_pool_increment: int = 1
    gateway_base_url: str = "http://127.0.0.1:8000"
    history_base_url: str = "http://127.0.0.1:8003"
    encryption_base_url: str = "http://127.0.0.1:8004"
    user_base_url: str = "http://127.0.0.1:8006"
    audit_base_url: str = "http://127.0.0.1:8007"
    service_auth_token: str = "chat-internal-service-token-dev-2026"
    audit_api_key: str = "chat-audit-ingest-key-dev-2026"
    request_timeout_seconds: float = 5.0
    max_message_chars: int = 4000


@lru_cache
def get_settings() -> Settings:
    return Settings()
