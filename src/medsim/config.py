"""Application configuration, with secrets excluded from representations."""

from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    """Load local runtime settings from environment and .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: Literal["development", "test", "production"] = "development"
    explorer_enabled: bool = False
    postgres_user: str = "medsim"
    postgres_password: SecretStr = SecretStr("")
    postgres_db: str = "medsim"
    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    llm_provider: Literal["ollama", "openai_compatible"] = "ollama"
    llm_base_url: str = "http://127.0.0.1:11434"
    llm_model: str = Field(default="qwen3.5:4b", min_length=1)
    llm_api_key: SecretStr = SecretStr("")
    llm_timeout_seconds: float = Field(default=30, gt=0, le=300)
    rag_max_output_tokens: int = Field(default=512, ge=128, le=2048)
    llm_health_timeout_seconds: float = Field(default=3, gt=0, le=10)

    @property
    def database_url(self) -> URL:
        """Build a driver URL without manual password escaping."""
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )
