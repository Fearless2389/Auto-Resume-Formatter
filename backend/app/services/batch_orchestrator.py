"""Batch generation: iterate employees × template → DOCX + (optional) PDF → ZIP.

Implements edges:
  * #4 — friendly filenames via FilenameRenderer (collision-safe within batch).
  * #6 — per-employee LLM failures don't kill the batch; batch ends 'partial'.
  * #9 — acquires + releases the template's soft lock.
  * #10 — disk-space pre-check before any work.
  * #15 — all writes go through safe_write_bytes.

PDF conversion is wired in via PdfConverter (M12); when unavailable the batch
still ships DOCX-only and the `generated_resume.error` records the conversion
failure without flipping the resume to `failed` status.
"""

from __future__ import annotations

import io
import logging
import shutil
import tempfile
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from docx import Document

from app.config import get_settings
from app.db import SessionLocal
from app.models.batch_job import BatchJob
from app.models.client import Client
from app.models.employee import Employee
from app.models.generated_resume import GeneratedResume
from app.models.template import Template
from app.services.ai import get_llm_client
from app.services.content_mapper import map_employee_to_template
from app.services.filename_renderer import render_filename
from app.services.hallucination_check import check_for_hallucinations
from app.services.storage import disk_free_bytes, safe_write_bytes, storage_subdir
from app.services.template_engine import render_template

_log = logging.getLogger(__name__)

# Rough working estimate; conservative side. v2 can replace with actual measurements.
_ESTIMATED_DOCX_BYTES = 80 * 1024  # 80 KB / output
_ESTIMATED_PDF_BYTES = 200 * 1024  # 200 KB / output


async def run_batch(batch_id: uuid.UUID) -> None:
    settings = get_settings()
    llm = get_llm_client()

    async with SessionLocal() as session:
        batch = await session.get(BatchJob, batch_id)
        if batch is None:
            _log.warning("run_batch: batch %s not found", batch_id)
            return

        template = await session.get(Template, batch.template_id)
        if template is None or template.status != "ready" or not template.prepped_docx_path:
            batch.status = "failed"
            batch.error = "Template is not ready for generation."
            batch.completed_at = datetime.now(timezone.utc)
            await session.commit()
            return

        client = await session.get(Client, template.client_id)
        client_name = client.name if client else "Client"
        filename_pattern = client.default_filename_pattern if client else "{FirstName}{LastName}_{ClientName}"

        # Pre-flight: disk-space check (#10).
        estimated = batch.total * (
            _ESTIMATED_DOCX_BYTES + (_ESTIMATED_PDF_BYTES if batch.generate_pdf else 0)
        )
        if disk_free_bytes(settings.storage_root) < int(estimated * 1.5):
            batch.status = "failed"
            batch.error = "Not enough disk space to run this batch."
            batch.completed_at = datetime.now(timezone.utc)
            await session.commit()
            return

        # Acquire soft lock (#9).
        template.locked_by_batch_id = batch.id
        batch.status = "running"
        await session.commit()

        prepped_path = settings.storage_root / template.prepped_docx_path
        output_dir = storage_subdir("generated", str(batch_id))
        taken_filenames: set[str] = set()
        expires_at = datetime.now(timezone.utc) + timedelta(days=settings.generated_retention_days or 0)

        try:
            for employee_id in batch.employee_ids:
                employee = await session.get(Employee, employee_id)
                if employee is None or employee.parse_status != "ready" or not employee.parsed_data:
                    batch.failed += 1
                    await session.commit()
                    continue

                filename = render_filename(
                    filename_pattern,
                    employee_name=employee.name,
                    client_name=client_name,
                    when=batch.created_at or datetime.now(timezone.utc),
                    extension="docx",
                    taken=taken_filenames,
                )
                taken_filenames.add(filename)

                generated = GeneratedResume(
                    id=uuid.uuid4(),
                    batch_job_id=batch.id,
                    employee_id=employee.id,
                    template_id=template.id,
                    filename=filename,
                    status="rendering",
                    expires_at=expires_at,
                )
                session.add(generated)
                await session.commit()

                try:
                    context = await map_employee_to_template(
                        parsed_data=employee.parsed_data,
                        placeholder_schema=template.placeholder_schema or {},
                        missing_field_policy=template.missing_field_policy,
                        missing_field_custom_text=template.missing_field_custom_text,
                        llm=llm,
                    )

                    rendered_bytes = render_template(prepped_path, context)

                    # Run hallucination check on the rendered content.
                    rendered_text = _extract_docx_plaintext(rendered_bytes)
                    report = check_for_hallucinations(rendered_text, employee.parsed_data)

                    if not report.is_clean:
                        generated.status = "failed"
                        generated.hallucination_report = report.model_dump(mode="json")
                        generated.error = "Hallucination check found unsupported facts in the output."
                        batch.failed += 1
                        await session.commit()
                        continue

                    docx_rel = f"generated/{batch.id}/{filename}"
                    await safe_write_bytes(settings.storage_root / docx_rel, rendered_bytes)
                    generated.docx_path = docx_rel

                    # PDF wiring lives in M12 / pdf_converter. Imported lazily so M10 can
                    # land before LibreOffice is installed.
                    if batch.generate_pdf:
                        try:
                            from app.services.pdf_converter import convert_to_pdf

                            pdf_rel = f"generated/{batch.id}/{Path(filename).stem}.pdf"
                            await convert_to_pdf(
                                settings.storage_root / docx_rel,
                                settings.storage_root / pdf_rel,
                            )
                            generated.pdf_path = pdf_rel
                        except Exception as exc:  # noqa: BLE001
                            _log.warning("PDF conversion failed for %s: %s", filename, exc)
                            generated.error = f"PDF conversion failed: {exc}"

                    generated.status = "ready"
                    batch.completed += 1
                    await session.commit()

                except Exception as exc:  # noqa: BLE001
                    _log.exception("Generation failed for employee %s in batch %s", employee_id, batch_id)
                    generated.status = "failed"
                    generated.error = str(exc)
                    batch.failed += 1
                    await session.commit()

            # ZIP up successful outputs.
            ready_outputs = [
                output_dir / f
                for f in (rel_path for rel_path in taken_filenames)
                if (output_dir / f).exists()
            ]
            if ready_outputs:
                zip_rel = f"batches/{batch.id}.zip"
                zip_full = settings.storage_root / zip_rel
                zip_full.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp:
                    tmp_path = Path(tmp.name)
                try:
                    with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zf:
                        for out in ready_outputs:
                            zf.write(out, arcname=out.name)
                            pdf_sibling = out.with_suffix(".pdf")
                            if pdf_sibling.exists():
                                zf.write(pdf_sibling, arcname=pdf_sibling.name)
                    shutil.move(str(tmp_path), str(zip_full))
                    batch.output_zip_path = zip_rel
                finally:
                    if tmp_path.exists():
                        tmp_path.unlink(missing_ok=True)

            if batch.failed == 0:
                batch.status = "completed"
            elif batch.completed == 0:
                batch.status = "failed"
                batch.error = "All resumes failed to generate."
            else:
                batch.status = "partial"
            batch.completed_at = datetime.now(timezone.utc)
            await session.commit()

        finally:
            # Always release the lock, even on unexpected errors.
            template.locked_by_batch_id = None
            await session.commit()


def _extract_docx_plaintext(docx_bytes: bytes) -> str:
    doc = Document(io.BytesIO(docx_bytes))
    parts: list[str] = []
    for p in doc.paragraphs:
        text = p.text.strip()
        if text:
            parts.append(text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                t = cell.text.strip()
                if t:
                    parts.append(t)
    return "\n".join(parts)
