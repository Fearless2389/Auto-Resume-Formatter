from __future__ import annotations

import httpx
import pytest
from pydantic import BaseModel

from app.services.ai import ollama_client as ollama_client_module
from app.services.ai.base import LLMParseError, LLMUnavailableError
from app.services.ai.ollama_client import OllamaClient


class _Tiny(BaseModel):
    greeting: str


def _patch_with_responses(monkeypatch: pytest.MonkeyPatch, responses: list[str]) -> None:
    """Replace httpx.AsyncClient *as imported by ollama_client* with a MockTransport build."""
    idx = {"i": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        body = {"message": {"role": "assistant", "content": responses[idx["i"]]}, "done": True}
        idx["i"] += 1
        return httpx.Response(200, json=body)

    transport = httpx.MockTransport(handler)
    real_cls = httpx.AsyncClient

    def factory(*_a, **kwargs):
        kwargs.pop("transport", None)
        return real_cls(transport=transport, timeout=kwargs.get("timeout"))

    monkeypatch.setattr(ollama_client_module.httpx, "AsyncClient", factory)


def _patch_with_status(monkeypatch: pytest.MonkeyPatch, status: int) -> None:
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(status, text="error")

    transport = httpx.MockTransport(handler)
    real_cls = httpx.AsyncClient

    def factory(*_a, **kwargs):
        kwargs.pop("transport", None)
        return real_cls(transport=transport, timeout=kwargs.get("timeout"))

    monkeypatch.setattr(ollama_client_module.httpx, "AsyncClient", factory)


@pytest.mark.asyncio
async def test_extract_structured_happy_path(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_with_responses(monkeypatch, ['{"greeting": "hello"}'])
    client = OllamaClient("http://localhost:11434", "llama3.1:8b-instruct-q4_K_M", timeout=5.0)
    result = await client.extract_structured("ignored", _Tiny)
    assert result.greeting == "hello"


@pytest.mark.asyncio
async def test_extract_structured_retries_on_bad_json(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_with_responses(monkeypatch, ["not json at all", '{"greeting": "hi"}'])
    client = OllamaClient("http://localhost:11434", "m", timeout=5.0)
    result = await client.extract_structured("ignored", _Tiny, retries=1)
    assert result.greeting == "hi"


@pytest.mark.asyncio
async def test_extract_structured_raises_after_exhausting_retries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_with_responses(monkeypatch, ["nope", "still nope"])
    client = OllamaClient("http://localhost:11434", "m", timeout=5.0)
    with pytest.raises(LLMParseError):
        await client.extract_structured("x", _Tiny, retries=1)


@pytest.mark.asyncio
async def test_extract_structured_surfaces_http_failure_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_with_status(monkeypatch, 503)
    client = OllamaClient("http://localhost:11434", "m", timeout=5.0)
    with pytest.raises(LLMUnavailableError):
        await client.extract_structured("x", _Tiny)
