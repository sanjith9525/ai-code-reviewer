"""Application settings loaded from environment variables / .env file."""
from __future__ import annotations

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ── LLM ──────────────────────────────────────────────────────────────────
    llm_model: str = "gpt-4o-mini"
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    litellm_api_base: Optional[str] = None

    # ── API server ────────────────────────────────────────────────────────────
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_debug: bool = False

    # ── Storage ───────────────────────────────────────────────────────────────
    db_path: str = "reviews.db"

    # ── GitHub ────────────────────────────────────────────────────────────────
    github_token: Optional[str] = None
    github_repo: Optional[str] = None

    # ── Review defaults ───────────────────────────────────────────────────────
    default_profile: str = "general"
    max_diff_size: int = 100_000  # characters


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
