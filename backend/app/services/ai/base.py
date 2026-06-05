"""Provider-agnostic LLM interface. Implementations live alongside (ollama_client, ...)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """Base for all LLM-layer errors."""


class LLMUnavailableError(LLMError):
    """Network or HTTP failure talking to the model server."""


class LLMParseError(LLMError):
    """The model returned content that couldn't be coerced into the expected schema."""


class LLMClient(ABC):
    """Async interface every provider implements."""

    @abstractmethod
    async def extract_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        system: str | None = None,
        retries: int = 1,
    ) -> T:
        """Call the model in structured-output mode; return a Pydantic instance."""

    @abstractmethod
    async def complete(self, prompt: str, *, system: str | None = None) -> str:
        """Free-form text completion."""
