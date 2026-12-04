from functools import lru_cache
from pathlib import Path
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

WORKSPACE_DIR = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "oracle-database-subsystem"
    app_env: str = "development"
    log_level: str = "INFO"
    db_mode: str = "sqlite"
    sqlite_db_path: str = str(WORKSPACE_DIR / "data" / "database_migrations.db")
    oracle_dsn: str = "localhost:1521/ORCLPDB1"
    oracle_user: str = "CHAT_OWNER"
    oracle_password: SecretStr = SecretStr("ChangeMe_Db#2026")
    oracle_pool_min: int = Field(default=1, ge=1)
    oracle_pool_max: int = Field(default=8, ge=1, le=50)
    oracle_pool_increment: int = Field(default=1, ge=1)
    migrations_path: Path = Path("sql/schema")
    admin_api_key: SecretStr = Field(
        default=SecretStr("chat-db-admin-key-dev-2026-32characters"), min_length=32
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
