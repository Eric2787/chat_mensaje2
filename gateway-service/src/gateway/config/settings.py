from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gateway_host: str = "0.0.0.0"
    gateway_port: int = 8000
    auth_service_url: str = "http://127.0.0.1:8005"
    message_service_url: str = "http://127.0.0.1:8002"
    user_service_url: str = "http://127.0.0.1:8006"
    audit_service_url: str = "http://127.0.0.1:8007"
    audit_api_key: str = "chat-audit-ingest-key-dev-2026"
    log_level: str = "INFO"
    auth_mode: str = "http"
    message_mode: str = "http"


settings = Settings()
