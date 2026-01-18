"""Configuration management using pydantic-settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Base settings for all Juniperware applications.

    Override in your app by subclassing and adding app-specific fields.
    Settings are loaded from environment variables and .env files.
    """

    model_config = SettingsConfigDict(
        env_prefix="JUNIPER_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Environment
    env: Literal["dev", "staging", "prod"] = "dev"
    debug: bool = False

    # Database
    database_url: str = Field(
        default="sqlite:///./data.db",
        description="Database connection string (SQLite or PostgreSQL)",
    )

    # Logging
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["text", "json"] = "text"

    # Paths
    data_dir: Path = Field(default=Path("./data"), description="Directory for data files")

    def is_sqlite(self) -> bool:
        """Check if using SQLite database."""
        return self.database_url.startswith("sqlite")

    def is_postgres(self) -> bool:
        """Check if using PostgreSQL database."""
        return self.database_url.startswith("postgresql")


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
