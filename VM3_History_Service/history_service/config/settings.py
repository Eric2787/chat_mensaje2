"""Configuracion centralizada del microservicio History Service."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field

WORKSPACE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseModel):
    """Parametros de configuracion cargados desde variables de entorno."""

    service_name: str = Field(default="history-service")
    service_version: str = Field(default="1.0.0")
    service_port: int = Field(default=8003, ge=1, le=65535)
    environment: str = Field(default="development")
    log_level: str = Field(default="INFO")
    db_mode: str = Field(default="sqlite")
    sqlite_db_path: str = Field(default=str(WORKSPACE_DIR / "data" / "history.db"))

    oracle_user: str = Field(default="HISTORY_SERVICE_USER")
    oracle_password: str = Field(default="change_me")
    oracle_dsn: str = Field(default="localhost:1521/ORCLPDB1")
    oracle_pool_min: int = Field(default=2, ge=1)
    oracle_pool_max: int = Field(default=10, ge=1)
    oracle_pool_increment: int = Field(default=1, ge=1)

    auth_service_base_url: str = Field(default="http://127.0.0.1:8005")
    audit_service_base_url: str = Field(default="http://127.0.0.1:8007")
    audit_api_key: str = Field(default="chat-audit-ingest-key-dev-2026")
    external_http_timeout_seconds: float = Field(default=3.0, gt=0.1)

    default_page_size: int = Field(default=50, ge=1, le=100)
    max_page_size: int = Field(default=100, ge=1, le=500)

    @classmethod
    def from_env(cls) -> "Settings":
        """Construye la configuracion leyendo variables de entorno del sistema."""
        return cls(
            service_name=os.getenv("SERVICE_NAME", "history-service"),
            service_version=os.getenv("SERVICE_VERSION", "1.0.0"),
            service_port=int(os.getenv("SERVICE_PORT", "8003")),
            environment=os.getenv("ENVIRONMENT", "development"),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            db_mode=os.getenv("DB_MODE", "sqlite"),
            sqlite_db_path=os.getenv(
                "HISTORY_SQLITE_DB_PATH",
                str(WORKSPACE_DIR / "data" / "history.db"),
            ),
            oracle_user=os.getenv("ORACLE_USER", "HISTORY_SERVICE_USER"),
            oracle_password=os.getenv("ORACLE_PASSWORD", "change_me"),
            oracle_dsn=os.getenv("ORACLE_DSN", "localhost:1521/ORCLPDB1"),
            oracle_pool_min=int(os.getenv("ORACLE_POOL_MIN", "2")),
            oracle_pool_max=int(os.getenv("ORACLE_POOL_MAX", "10")),
            oracle_pool_increment=int(os.getenv("ORACLE_POOL_INCREMENT", "1")),
            auth_service_base_url=os.getenv(
                "AUTH_SERVICE_BASE_URL", "http://127.0.0.1:8005"
            ),
            audit_service_base_url=os.getenv(
                "AUDIT_SERVICE_BASE_URL", "http://127.0.0.1:8007"
            ),
            audit_api_key=os.getenv(
                "AUDIT_INGEST_API_KEY", "chat-audit-ingest-key-dev-2026"
            ),
            external_http_timeout_seconds=float(
                os.getenv("EXTERNAL_HTTP_TIMEOUT_SECONDS", "3.0")
            ),
            default_page_size=int(os.getenv("DEFAULT_PAGE_SIZE", "50")),
            max_page_size=int(os.getenv("MAX_PAGE_SIZE", "100")),
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retorna la instancia cacheada de configuracion del servicio."""
    return Settings.from_env()
