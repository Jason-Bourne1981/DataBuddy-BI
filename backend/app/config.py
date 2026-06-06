"""Application configuration loaded from env / .env file."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # PostgreSQL (Contract / audit storage)
    database_url: str = "postgresql://postgres:postgres@localhost:5432/databuddy"

    # Apache Doris (analytics, MySQL protocol)
    doris_host: str = "localhost"
    doris_port: int = 9030
    doris_user: str = "root"
    doris_password: str = ""
    doris_database: str = "databuddy_demo"

    # LLM providers
    claude_api_key: str = ""
    claude_model: str = "claude-sonnet-4-6"
    qwen_base_url: str = "http://localhost:8001/v1"
    qwen_model: str = "Qwen2.5-72B-Instruct"

    # App
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000"


# Module-level singleton; tests can override via monkeypatch
settings = Settings()
