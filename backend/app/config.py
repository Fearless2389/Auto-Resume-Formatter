from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "resume-formatter"
    debug: bool = False

    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/resume_formatter",
        description="Async SQLAlchemy URL. Use the asyncpg driver.",
    )

    storage_root: Path = Field(
        default=Path(__file__).resolve().parent.parent / "storage",
        description="Root directory for all uploaded and generated files.",
    )

    max_upload_bytes: int = Field(default=10 * 1024 * 1024, description="10 MB cap on any single upload.")
    min_extracted_text_chars: int = Field(
        default=80,
        description="Below this, an extracted PDF/DOCX is treated as empty/scanned.",
    )

    ollama_url: str = Field(default="http://localhost:11434")
    ollama_model: str = Field(default="llama3.1:8b-instruct-q4_K_M")
    ollama_timeout_seconds: float = Field(default=60.0)

    libreoffice_path: str = Field(
        default="soffice",
        description="Command name or absolute path to LibreOffice. Set per-machine in .env.",
    )
    libreoffice_timeout_seconds: float = Field(default=30.0)

    generated_retention_days: int = Field(
        default=30,
        description="Generated files older than this are purged. 0 disables cleanup.",
    )
    cleanup_interval_seconds: int = Field(default=24 * 3600)

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
