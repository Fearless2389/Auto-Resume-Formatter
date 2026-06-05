"""Resume parsing: raw bytes (PDF/DOCX) -> plain text."""

from __future__ import annotations

from app.services.file_validator import FileFormat
from app.services.resume_parser.docx import extract_docx_text
from app.services.resume_parser.pdf import extract_pdf_text

__all__ = ["FileFormat", "extract_text", "extract_pdf_text", "extract_docx_text"]


def extract_text(data: bytes, fmt: FileFormat) -> str:
    if fmt is FileFormat.PDF:
        return extract_pdf_text(data)
    if fmt is FileFormat.DOCX:
        return extract_docx_text(data)
    raise ValueError(f"Unsupported format: {fmt!r}")
