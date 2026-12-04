"""Environment-based settings without hidden secrets."""
from dataclasses import dataclass, field
import os
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[2]
WORKSPACE_DIR = SERVICE_DIR.parent


def csv(name: str, default: str) -> tuple[str, ...]:
    return tuple(x.strip() for x in os.getenv(name, default).split(",") if x.strip())


def _resolve_path(env_val: str | None, default_rel: str) -> Path:
    p = Path(env_val) if env_val else (SERVICE_DIR / default_rel)
    if not p.is_absolute():
        p = SERVICE_DIR / p
    return p


@dataclass(frozen=True, slots=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    app_host: str = os.getenv("APP_HOST", "0.0.0.0")
    app_port: int = int(os.getenv("APP_PORT", "8005"))
    db_mode: str = os.getenv("DB_MODE", "sqlite")
    sqlite_db_path: str = os.getenv(
        "AUTH_SQLITE_DB_PATH", str(WORKSPACE_DIR / "data" / "auth.db")
    )
    oracle_host: str = os.getenv("ORACLE_HOST", "127.0.0.1")
    oracle_port: int = int(os.getenv("ORACLE_PORT", "1521"))
    oracle_service_name: str = os.getenv("ORACLE_SERVICE_NAME", "ORCLPDB1")
    oracle_user: str = os.getenv("ORACLE_USER", "AUTH_SERVICE_USER")
    oracle_password: str = os.getenv("ORACLE_PASSWORD", "CHANGE_ME")
    jwt_private_key_path: Path = field(
        default_factory=lambda: _resolve_path(
            os.getenv("JWT_PRIVATE_KEY_PATH"), "secrets/jwt_private.pem"
        )
    )
    jwt_public_key_path: Path = field(
        default_factory=lambda: _resolve_path(
            os.getenv("JWT_PUBLIC_KEY_PATH"), "secrets/jwt_public.pem"
        )
    )
    jwt_issuer: str = os.getenv("JWT_ISSUER", "chat-auth-service")
    jwt_audience: str = os.getenv("JWT_AUDIENCE", "chat-services")
    jwt_kid: str = os.getenv("JWT_KID", "auth-rsa-current")
    access_token_minutes: int = int(os.getenv("ACCESS_TOKEN_MINUTES", "60"))
    refresh_token_days: int = int(os.getenv("REFRESH_TOKEN_DAYS", "7"))
    max_login_attempts: int = int(os.getenv("MAX_LOGIN_ATTEMPTS", "5"))
    login_attempt_window_minutes: int = int(
        os.getenv("LOGIN_ATTEMPT_WINDOW_MINUTES", "15")
    )
    account_lock_minutes: int = int(os.getenv("ACCOUNT_LOCK_MINUTES", "15"))
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: csv("CORS_ORIGINS", "*")
    )
    trusted_hosts: tuple[str, ...] = field(
        default_factory=lambda: csv("TRUSTED_HOSTS", "*")
    )
    request_max_bytes: int = int(os.getenv("REQUEST_MAX_BYTES", "1048576"))
    oracle_pool_min: int = int(os.getenv("ORACLE_POOL_MIN", "1"))
    oracle_pool_max: int = int(os.getenv("ORACLE_POOL_MAX", "8"))
    oracle_pool_increment: int = int(os.getenv("ORACLE_POOL_INCREMENT", "1"))
    refresh_hmac_secret: str = os.getenv(
        "REFRESH_HMAC_SECRET", "CHANGE_ME_WITH_32_RANDOM_BYTES"
    )
    initial_user_status: str = os.getenv("INITIAL_USER_STATUS", "ACTIVE")
    service_auth_token: str = os.getenv(
        "SERVICE_AUTH_TOKEN", "chat-internal-service-token-dev-2026"
    )
    user_service_url: str = os.getenv("USER_SERVICE_URL", "http://127.0.0.1:8006")
    audit_service_url: str = os.getenv("AUDIT_SERVICE_URL", "http://127.0.0.1:8007")
    audit_api_key: str = os.getenv(
        "AUDIT_INGEST_API_KEY", "chat-audit-ingest-key-dev-2026"
    )

    @property
    def dsn(self) -> str:
        return f"{self.oracle_host}:{self.oracle_port}/{self.oracle_service_name}"

    def validate(self) -> None:
        if self.app_env == "production" and (
            "CHANGE_ME" in self.oracle_password
            or "CHANGE_ME" in self.refresh_hmac_secret
        ):
            raise RuntimeError("Production secrets are not configured")
        if self.access_token_minutes < 1 or self.refresh_token_days < 1:
            raise RuntimeError("Token lifetimes must be positive")
