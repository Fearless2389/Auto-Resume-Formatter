"""Ollama implementation of LLMClient.

Edge cases #6 (timeout/unreachable surfaces as LLMUnavailableError) and #8
(global asyncio.Semaphore(1) serializes calls against the single 8GB GPU).
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.services.ai.base import (
    LLMClient,
    LLMParseError,
    LLMUnavailableError,
)

T = TypeVar("T", bound=BaseModel)
_log = logging.getLogger(__name__)

# Process-global concurrency cap on the LLM. Edge #8.
_semaphore = asyncio.Semaphore(1)


class OllamaClient(LLMClient):
    def __init__(self, base_url: str, model: str, timeout: float) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout

    async def extract_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        system: str | None = None,
        retries: int = 1,
    ) -> T:
        json_schema = schema.model_json_schema()
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        last_error: Exception | None = None
        for attempt in range(retries + 1):
            content = await self._chat(messages, format_=json_schema)
            try:
                payload = json.loads(content)
                return schema.model_validate(payload)
            except (json.JSONDecodeError, ValidationError) as exc:
                last_error = exc
                _log.warning("Ollama returned invalid JSON (attempt %d): %s", attempt + 1, exc)
                if attempt < retries:
                    messages.append({"role": "assistant", "content": content})
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "Your previous response was not valid JSON matching the schema. "
                                "Reply ONLY with valid JSON matching the schema."
                            ),
                        }
                    )
        raise LLMParseError(
            f"Ollama could not produce valid JSON after {retries + 1} attempts: {last_error}"
        )

    async def complete(self, prompt: str, *, system: str | None = None) -> str:
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return await self._chat(messages, format_=None)

    async def _chat(self, messages: list[dict[str, str]], format_: Any) -> str:
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0},
        }
        if format_ is not None:
            payload["format"] = format_

        async with _semaphore:
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.post(f"{self._base_url}/api/chat", json=payload)
                    resp.raise_for_status()
            except httpx.HTTPError as exc:
                raise LLMUnavailableError(f"Ollama call failed: {exc}") from exc

        data = resp.json()
        return data.get("message", {}).get("content", "")
