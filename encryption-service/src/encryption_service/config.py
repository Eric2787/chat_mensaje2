from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: str = "development"
    log_level: str = "INFO"
    max_payload_bytes: int = 1_048_576
    db_mode: str = "sqlite"
    sqlite_db_path: str = str(Path(__file__).resolve().parents[3] / "data" / "encryption.db")
    oracle_dsn: str = "localhost:1521/ORCLPDB1"
    oracle_user: str = "ENCRYPTION_SERVICE_USER"
    oracle_password: str = "ChangeMe_Enc#2026"
    encryption_master_key_b64: str = "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY="
    request_timeout_seconds: float = 5.0
