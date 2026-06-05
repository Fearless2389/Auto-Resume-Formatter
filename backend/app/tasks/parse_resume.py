"""Background task: parse an uploaded employee resume into structured `parsed_data`.

Edge #2 (scanned/empty PDFs): rejected before the LLM call with a clear message.
Edge #6 (Ollama unreachable): surfaced as `parse_status='failed'` with the error.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from app.config import get_settings
from app.db import SessionLocal
from app.models.employee import Employee
from app.schemas.employee import EmployeeData
from app.services.ai import LLMError, get_llm_client
from app.services.file_validator import FileFormat
from app.services.resume_parser import extract_text

_log = logging.getLogger(__name__)


_SYSTEM_PROMPT = (
    "You are a precise resume parser. Extract structured information from the resume text. "
    "Use ONLY facts present in the text. Do not invent skills, employers, dates, certifications, "
    "or contact details. If a field is missing, leave it null or empty."
)

_USER_PROMPT_TEMPLATE = (
    "Extract structured resume data from the following text. "
    "Reply with JSON matching the schema.\n\n"
    "Resume text:\n"
    "---\n"
    "{text}\n"
    "---"
)

_LLM_TEXT_MAX_CHARS = 30000


async def parse_resume(employee_id: uuid.UUID) -> None:
    settings = get_settings()
    llm = get_llm_client()

    async with SessionLocal() as session:
        employee = await session.get(Employee, employee_id)
        if employee is None:
            _log.warning("parse_resume: employee %s not found", employee_id)
            return

        employee.parse_status = "parsing"
        employee.parse_error = None
        await session.commit()
        await session.refresh(employee)

        try:
            data_bytes = (settings.storage_root / employee.raw_file_path).read_bytes()
            fmt = FileFormat(employee.raw_file_format)
            text = extract_text(data_bytes, fmt)
            employee.raw_text_length = len(text)

            if len(text) < settings.min_extracted_text_chars:
                raise _ParseFailure(
                    "no_readable_text",
                    "No readable text found in the file. Scanned PDFs require OCR, which is not "
                    "supported in this version. Please upload a text-based PDF or DOCX.",
                )

            llm_input = text[:_LLM_TEXT_MAX_CHARS]
            extracted = await llm.extract_structured(
                _USER_PROMPT_TEMPLATE.format(text=llm_input),
                EmployeeData,
                system=_SYSTEM_PROMPT,
                retries=1,
            )

            employee.parsed_data = extracted.model_dump(mode="json")
            if extracted.name:
                employee.name = extracted.name[:255]
            if extracted.email:
                employee.email = extracted.email[:255]
            if extracted.phone:
                employee.phone = extracted.phone[:64]
            if extracted.location:
                employee.location = extracted.location[:255]
            employee.parse_status = "ready"
            employee.parse_error = None
            await session.commit()

        except _ParseFailure as exc:
            _log.info("parse_resume: %s for %s: %s", exc.code, employee_id, exc.message)
            employee.parse_status = "failed"
            employee.parse_error = exc.message
            await session.commit()

        except LLMError as exc:
            _log.warning("parse_resume: LLM failure for %s: %s", employee_id, exc)
            employee.parse_status = "failed"
            employee.parse_error = f"LLM extraction failed: {exc}"
            await session.commit()

        except FileNotFoundError:
            _log.error("parse_resume: file missing for %s at %s", employee_id, employee.raw_file_path)
            employee.parse_status = "failed"
            employee.parse_error = "The uploaded file is missing from storage."
            await session.commit()

        except Exception as exc:  # noqa: BLE001
            _log.exception("parse_resume: unexpected failure for %s", employee_id)
            employee.parse_status = "failed"
            employee.parse_error = f"Unexpected error: {exc}"
            await session.commit()


class _ParseFailure(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)
