"""Regenerate a single resume from an existing GeneratedResume row.

Same pipeline as a batch-of-one, except a `regeneration_note` may be passed
into the ContentMapper to nudge the LLM ("make the summary more technical").
"""

from __future__ import annotations

import io
import logging
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from docx import Document

from app.config import get_settings
from app.db import SessionLocal
from app.models.client import Client
from app.models.employee import Employee
from app.models.generated_resume import GeneratedResume
from app.models.template import Template
from app.services.ai import get_llm_client
from app.services.content_mapper import map_employee_to_template
from app.services.filename_renderer import render_filename
from app.services.hallucination_check import check_for_hallucinations
from app.services.storage import safe_write_bytes
from app.services.template_engine import render_template

_log = logging.getLogger(__name__)


async def regenerate_one(new_generated_id: uuid.UUID) -> None:
    settings = get_settings()
    llm = get_llm_client()

    async with SessionLocal() as session:
        generated = await session.get(GeneratedResume, new_generated_id)
        if generated is None:
            _log.warning("regenerate_one: row %s not found", new_generated_id)
            return

        template = await session.get(Template, generated.template_id)
        employee = await session.get(Employee, generated.employee_id)
        if template is None or employee is None or not template.prepped_docx_path:
            generated.status = "failed"
            generated.error = "Template or employee no longer available."
            await session.commit()
            return

        client = await session.get(Client, template.client_id)
        client_name = client.name if client else "Client"
        pattern = client.default_filename_pattern if client else "{FirstName}{LastName}_{ClientName}"

        prepped_path = settings.storage_root / template.prepped_docx_path
        generated.status = "rendering"
        await session.commit()

        try:
            context = await map_employee_to_template(
                parsed_data=employee.parsed_data or {},
                placeholder_schema=template.placeholder_schema or {},
                missing_field_policy=template.missing_field_policy,
                missing_field_custom_text=template.missing_field_custom_text,
                llm=llm,
                reviewer_note=generated.regeneration_note,
            )
            rendered_bytes = render_template(prepped_path, context)
            rendered_text = _extract_docx_plaintext(rendered_bytes)
            report = check_for_hallucinations(rendered_text, employee.parsed_data or {})

            if not report.is_clean:
                generated.status = "failed"
                generated.hallucination_report = report.model_dump(mode="json")
                generated.error = "Hallucination check found unsupported facts in the output."
                await session.commit()
                return

            filename = render_filename(
                pattern,
                employee_name=employee.name,
                client_name=client_name,
                when=datetime.now(timezone.utc),
                extension="docx",
            )
            # Append -regen suffix so we don't overwrite the original.
            stem, _, ext = filename.rpartition(".")
            filename = f"{stem}-regen-{str(generated.id)[:8]}.{ext}"

            docx_rel = f"generated/regenerated/{generated.id}/{filename}"
            await safe_write_bytes(settings.storage_root / docx_rel, rendered_bytes)
            generated.docx_path = docx_rel
            generated.filename = filename
            generated.status = "ready"
            generated.error = None
            await session.commit()

        except Exception as exc:  # noqa: BLE001
            _log.exception("regenerate_one failed for %s", new_generated_id)
            generated.status = "failed"
            generated.error = str(exc)
            await session.commit()


def _extract_docx_plaintext(docx_bytes: bytes) -> str:
    doc = Document(io.BytesIO(docx_bytes))
    parts: list[str] = []
    for p in doc.paragraphs:
        text = p.text.strip()
        if text:
            parts.append(text)
    return "\n".join(parts)
