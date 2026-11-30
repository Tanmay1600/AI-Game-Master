"""Application configuration loaded from environment variables."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for AI Game Master."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_host: str = "0.0.0.0"
    app_port: int = 8000
    world_config_path: Path = Path("config/world.yaml")
    database_path: Path = Path("data/game_master.db")
    log_dir: Path = Path("logs")

    # LLM configuration (used in Stage 2+)
    llm_base_url: str = "http://localhost:11434/v1"
    llm_model: str = "qwen3:4b"
    llm_api_key: str = "none"
    llm_timeout_seconds: float = 25.0
    mock_llm: bool = True


def get_settings() -> Settings:
    """Return a Settings instance populated from the environment."""
    return Settings()
