from __future__ import annotations

import io

import pdfplumber


def extract_pdf_text(data: bytes) -> str:
    """Best-effort text extraction. Scanned PDFs without a text layer return ''."""
    parts: list[str] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            text = text.strip()
            if text:
                parts.append(text)
    return "\n\n".join(parts)
