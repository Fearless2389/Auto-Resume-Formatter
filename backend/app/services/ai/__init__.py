from __future__ import annotations

from functools import lru_cache

from app.config import get_settings
from app.services.ai.base import (
    LLMClient,
    LLMError,
    LLMParseError,
    LLMUnavailableError,
)
from app.services.ai.ollama_client import OllamaClient

__all__ = [
    "LLMClient",
    "LLMError",
    "LLMParseError",
    "LLMUnavailableError",
    "OllamaClient",
    "get_llm_client",
    "reset_llm_client_cache",
]


@lru_cache(maxsize=1)
def get_llm_client() -> LLMClient:
    settings = get_settings()
    return OllamaClient(
        base_url=settings.ollama_url,
        model=settings.ollama_model,
        timeout=settings.ollama_timeout_seconds,
    )


def reset_llm_client_cache() -> None:
    """Drop the cached client (used by tests after monkeypatching settings)."""
    get_llm_client.cache_clear()
