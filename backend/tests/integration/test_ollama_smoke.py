"""Smoke test against a real Ollama instance. Auto-skipped if Ollama isn't reachable."""

from __future__ import annotations

import httpx
import pytest
from pydantic import BaseModel

from app.config import get_settings
from app.services.ai import OllamaClient


class _Tiny(BaseModel):
    greeting: str


@pytest.mark.asyncio
async def test_ollama_extract_structured_smoke() -> None:
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=2.0) as c:
            r = await c.get(f"{settings.ollama_url}/api/tags")
            r.raise_for_status()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Ollama not reachable at {settings.ollama_url}: {exc}")

    client = OllamaClient(
        base_url=settings.ollama_url,
        model=settings.ollama_model,
        timeout=settings.ollama_timeout_seconds,
    )
    result = await client.extract_structured(
        'Respond with JSON that has field "greeting" containing the word hello (lowercase).',
        _Tiny,
    )
    assert isinstance(result.greeting, str)
    assert len(result.greeting) > 0
