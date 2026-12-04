from pathlib import Path
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

WORKSPACE_DIR = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MONITOR_", env_file=".env", extra="ignore"
    )
    db_mode: str = "sqlite"
    sqlite_db_path: str = str(WORKSPACE_DIR / "data" / "monitoring.db")
    oracle_user: str = "MONITORING_APP"
    oracle_password: SecretStr = SecretStr("ChangeMe_Mon#2026")
    oracle_dsn: str = "localhost:1521/ORCLPDB1"
    admin_api_key: SecretStr = Field(
        default=SecretStr("chat-monitor-admin-key-dev-2026-32chars"), min_length=32
    )
    heartbeat_secret: SecretStr = Field(
        default=SecretStr("chat-monitor-heartbeat-secret-dev-2026"), min_length=32
    )
    audit_base_url: str = "http://127.0.0.1:8007"
    audit_bearer_token: SecretStr = SecretStr("chat-audit-ingest-key-dev-2026")
    gateway_url: str = "http://127.0.0.1:8000"
    message_url: str = "http://127.0.0.1:8002"
    history_url: str = "http://127.0.0.1:8003"
    encryption_url: str = "http://127.0.0.1:8004"
    authentication_url: str = "http://127.0.0.1:8005"
    user_url: str = "http://127.0.0.1:8006"
    audit_url: str = "http://127.0.0.1:8007"
    check_interval_seconds: int = Field(default=5, ge=1, le=300)
    http_timeout_seconds: float = Field(default=2, gt=0, le=30)
    heartbeat_ttl_seconds: int = Field(default=30, ge=5, le=3600)
    degraded_latency_ms: int = Field(default=1000, ge=1)
    failures_before_down: int = Field(default=2, ge=1, le=10)
    log_level: str = "INFO"
