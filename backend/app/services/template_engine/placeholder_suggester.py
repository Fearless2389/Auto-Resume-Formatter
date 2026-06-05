"""LLM-driven placeholder schema suggester.

Given a `TemplateStructure` from the analyzer, asks the LLM to propose a
placeholder for each section: a snake_case name, a type, a section_label,
the paragraph_index where the marker should be inserted, plus reasonable
overflow caps (`max_chars` / `max_items`).
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, Field

from app.services.ai import LLMClient
from app.services.template_engine.analyzer import TemplateStructure

PlaceholderType = Literal["string", "list[string]"]


class _SuggestedPlaceholder(BaseModel):
    name: str = Field(description="snake_case identifier")
    type: PlaceholderType
    section_label: str
    paragraph_index: int = Field(
        description="Index (in the original DOCX paragraph order) where the marker should be inserted."
    )
    max_chars: int | None = None
    max_items: int | None = None


class _SuggestedSchemaResult(BaseModel):
    placeholders: list[_SuggestedPlaceholder]


_SYSTEM_PROMPT = (
    "You design placeholder schemas for resume templates. Given the template's "
    "detected sections, propose ONE placeholder per section. Use snake_case names "
    "(e.g. summary, skills, experience). Pick 'string' for free-form text (summary, "
    "about) and 'list[string]' for itemized content (skills, certifications, bullet "
    "points). Set reasonable caps: summaries ~400 chars; skills/certifications ~12 "
    "items; experience/education ~5 items, 800 chars. Set paragraph_index to the "
    "paragraph right after the heading (heading.paragraph_index + 1)."
)


async def suggest_placeholders(structure: TemplateStructure, llm: LLMClient) -> dict[str, dict]:
    """Return a placeholder_schema dict (JSONB-shaped) for the template."""
    if not structure.sections:
        return {}

    sections_summary = [
        {
            "heading": s.heading,
            "style": s.style_name,
            "heading_paragraph_index": s.paragraph_index,
            "body_preview": s.body_preview,
        }
        for s in structure.sections
    ]

    prompt = (
        "Template sections (in order):\n"
        + json.dumps(sections_summary, indent=2)
        + "\n\nProduce a placeholder for each section."
    )

    result = await llm.extract_structured(
        prompt,
        _SuggestedSchemaResult,
        system=_SYSTEM_PROMPT,
        retries=1,
    )

    schema: dict[str, dict] = {}
    for ph in result.placeholders:
        if not ph.name or ph.name in schema:
            continue
        schema[ph.name] = {
            "type": ph.type,
            "section_label": ph.section_label,
            "paragraph_index": ph.paragraph_index,
            "max_chars": ph.max_chars,
            "max_items": ph.max_items,
        }
    return schema
