"""Background task: analyze an uploaded template + ask the LLM for placeholders.

On any failure the template is marked `failed` with a human-readable error.
"""

from __future__ import annotations

import logging
import re
import uuid

from app.config import get_settings
from app.db import SessionLocal
from app.models.template import Template
from app.services.ai import LLMError, get_llm_client
from app.services.template_engine import (
    TemplateAnalysisError,
    analyze_template,
    suggest_placeholders,
)
from app.services.template_engine.analyzer import TemplateStructure

_log = logging.getLogger(__name__)


async def prep_template(template_id: uuid.UUID) -> None:
    settings = get_settings()
    llm = get_llm_client()
    async with SessionLocal() as session:
        template = await session.get(Template, template_id)
        if template is None:
            _log.warning("prep_template: template %s not found", template_id)
            return

        template.status = "analyzing"
        template.error = None
        await session.commit()

        try:
            data = (settings.storage_root / template.original_docx_path).read_bytes()
            structure = analyze_template(data)
        except TemplateAnalysisError as exc:
            template.status = "failed"
            template.error = str(exc)
            await session.commit()
            return
        except FileNotFoundError:
            template.status = "failed"
            template.error = "Uploaded template file is missing from storage."
            await session.commit()
            return

        template.template_warnings = structure.warnings_payload()

        if structure.has_blocking_warnings:
            template.status = "failed"
            blocking = [w for w in structure.warnings if w.severity == "block"]
            template.error = "; ".join(w.message for w in blocking)
            await session.commit()
            return

        try:
            suggested = await suggest_placeholders(structure, llm)
        except LLMError as exc:
            _log.warning("prep_template: LLM failed; falling back to stub: %s", exc)
            suggested = _stub_suggestion(structure)

        template.suggested_schema = suggested
        template.status = "awaiting_confirmation"
        await session.commit()


def _stub_suggestion(structure: TemplateStructure) -> dict:
    """Fallback when the LLM is unreachable. User can edit before confirming."""
    schema: dict[str, dict] = {}
    for section in structure.sections:
        key = _slug(section.heading)
        if not key or key in schema:
            continue
        schema[key] = {
            "type": "string",
            "section_label": section.heading,
            "paragraph_index": section.paragraph_index + 1,
            "max_chars": 800,
        }
    return schema


_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slug(text: str) -> str:
    s = _SLUG_RE.sub("_", text.lower()).strip("_")[:64]
    return s or "section"
