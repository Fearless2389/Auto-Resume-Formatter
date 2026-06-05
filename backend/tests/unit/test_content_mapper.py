from __future__ import annotations

from typing import Any, TypeVar

from pydantic import BaseModel

from app.services.ai.base import LLMClient
from app.services.content_mapper import map_employee_to_template

T = TypeVar("T", bound=BaseModel)


class FakeLLMClient(LLMClient):
    """Returns canned values keyed by the placeholder name found in the prompt."""

    def __init__(self, by_placeholder: dict[str, Any]) -> None:
        self.by_placeholder = by_placeholder
        self.prompts: list[str] = []

    async def extract_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        system: str | None = None,
        retries: int = 1,
    ) -> T:
        self.prompts.append(prompt)
        # Find which placeholder this call is about by scanning the prompt.
        for name, value in self.by_placeholder.items():
            if f"'{name}'" in prompt:
                if hasattr(schema, "model_fields") and "items" in schema.model_fields:
                    return schema.model_validate({"items": value})  # type: ignore[no-any-return]
                return schema.model_validate({"value": value})  # type: ignore[no-any-return]
        # Default: empty
        if hasattr(schema, "model_fields") and "items" in schema.model_fields:
            return schema.model_validate({"items": []})  # type: ignore[no-any-return]
        return schema.model_validate({"value": None})  # type: ignore[no-any-return]

    async def complete(self, prompt: str, *, system: str | None = None) -> str:
        return ""


async def test_mapper_fills_string_and_list_placeholders() -> None:
    parsed = {
        "summary": "Senior engineer with eight years of experience.",
        "skills": ["Python", "FastAPI", "AWS"],
        "experience": [{"title": "Senior", "company": "Acme", "start_date": "2020", "end_date": "2024"}],
        "certifications": [],
    }
    schema = {
        "summary": {"type": "string", "section_label": "Summary", "max_chars": 200},
        "skills": {"type": "list[string]", "section_label": "Skills", "max_items": 5},
        "certifications": {"type": "list[string]", "section_label": "Certifications", "max_items": 5},
    }
    llm = FakeLLMClient(
        {
            "summary": "Senior engineer with eight years of experience.",
            "skills": ["Python", "FastAPI", "AWS"],
        }
    )

    out = await map_employee_to_template(
        parsed_data=parsed,
        placeholder_schema=schema,
        missing_field_policy="dash",
        missing_field_custom_text=None,
        llm=llm,
    )

    assert out["summary"] == "Senior engineer with eight years of experience."
    assert out["skills"] == "Python, FastAPI, AWS"
    # certifications subset has no content -> missing policy 'dash'
    assert out["certifications"] == "—"


async def test_mapper_respects_max_chars_truncation() -> None:
    parsed = {"summary": "x" * 500}
    schema = {"summary": {"type": "string", "section_label": "Summary", "max_chars": 50}}
    llm = FakeLLMClient({"summary": "x" * 500})
    out = await map_employee_to_template(
        parsed_data=parsed,
        placeholder_schema=schema,
        missing_field_policy="blank",
        missing_field_custom_text=None,
        llm=llm,
    )
    assert len(out["summary"]) <= 50
    assert out["summary"].endswith("…")


async def test_mapper_skip_section_policy() -> None:
    schema = {"skills": {"type": "list[string]", "section_label": "Skills"}}
    llm = FakeLLMClient({})
    out = await map_employee_to_template(
        parsed_data={"skills": []},
        placeholder_schema=schema,
        missing_field_policy="skip_section",
        missing_field_custom_text=None,
        llm=llm,
    )
    assert out["skills"] == ""


async def test_mapper_custom_text_policy() -> None:
    schema = {"certifications": {"type": "list[string]", "section_label": "Certs"}}
    llm = FakeLLMClient({})
    out = await map_employee_to_template(
        parsed_data={"certifications": []},
        placeholder_schema=schema,
        missing_field_policy="custom_text",
        missing_field_custom_text="None available.",
        llm=llm,
    )
    assert out["certifications"] == "None available."
