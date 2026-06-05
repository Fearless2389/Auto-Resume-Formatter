"""DOCX → PDF via LibreOffice headless. Edge case #7 (timeout / retry).

If LibreOffice isn't installed or the path is wrong, the user-facing error
points to the .env LIBREOFFICE_PATH knob. PDF failures don't block DOCX
delivery — the batch orchestrator records the conversion error and continues.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from app.config import get_settings

_log = logging.getLogger(__name__)


class PdfConversionError(Exception):
    pass


async def convert_to_pdf(docx_path: Path, output_pdf: Path) -> None:
    settings = get_settings()
    output_pdf.parent.mkdir(parents=True, exist_ok=True)

    last_error: Exception | None = None
    for attempt in range(2):
        try:
            proc = await asyncio.create_subprocess_exec(
                settings.libreoffice_path,
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(output_pdf.parent),
                str(docx_path),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as exc:
            raise PdfConversionError(
                f"LibreOffice not found at '{settings.libreoffice_path}'. "
                "Install LibreOffice and/or set LIBREOFFICE_PATH in .env."
            ) from exc

        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=settings.libreoffice_timeout_seconds
            )
        except asyncio.TimeoutError as exc:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            last_error = PdfConversionError(
                f"LibreOffice timed out after {settings.libreoffice_timeout_seconds}s"
            )
            if attempt == 1:
                raise last_error from exc
            continue

        if proc.returncode != 0:
            last_error = PdfConversionError(
                f"LibreOffice exit code {proc.returncode}: {stderr.decode(errors='ignore').strip()}"
            )
            if attempt == 1:
                raise last_error
            continue

        # LibreOffice writes <stem>.pdf into outdir; rename if caller wanted a different name.
        produced = output_pdf.parent / (docx_path.stem + ".pdf")
        if produced != output_pdf:
            if output_pdf.exists():
                output_pdf.unlink()
            produced.replace(output_pdf)

        if not output_pdf.exists():
            last_error = PdfConversionError("LibreOffice completed but the PDF output is missing.")
            if attempt == 1:
                raise last_error
            continue

        return

    if last_error:
        raise last_error
