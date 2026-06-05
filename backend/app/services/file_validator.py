"""Upload validation: extension allow-list, magic bytes, size cap, password detection.

Covers edge cases #1 (validation), #3 (password-protected), #11 (returns SHA-256 for dedup).
"""

from __future__ import annotations

import hashlib
import io
import zipfile
from enum import StrEnum


class FileFormat(StrEnum):
    PDF = "pdf"
    DOCX = "docx"


ALLOWED_EMPLOYEE_FORMATS: tuple[FileFormat, ...] = (FileFormat.PDF, FileFormat.DOCX)
ALLOWED_TEMPLATE_FORMATS: tuple[FileFormat, ...] = (FileFormat.DOCX,)


class FileValidationError(Exception):
    """Raised when an uploaded file fails validation. Has a stable `code` for clients."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


# Magic bytes
_PDF_MAGIC = b"%PDF"
_ZIP_MAGIC = b"PK\x03\x04"
# Password-protected DOCX is wrapped in an OLE2 Compound File container instead of a ZIP.
_OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def validate_upload(
    data: bytes,
    filename: str,
    *,
    allowed: tuple[FileFormat, ...],
    max_bytes: int,
) -> tuple[FileFormat, str]:
    """Validate an uploaded file. Returns (detected_format, sha256_hex).

    Raises FileValidationError with a stable code on any failure.
    """
    if not data:
        raise FileValidationError("empty_file", "The uploaded file is empty.")
    if len(data) > max_bytes:
        raise FileValidationError(
            "too_large",
            f"File is {len(data):,} bytes; the limit is {max_bytes:,} bytes.",
        )

    detected = _detect_format(data)
    if detected is None:
        raise FileValidationError(
            "unsupported_format",
            "Unrecognized file format. Only PDF and DOCX files are supported.",
        )

    if detected not in allowed:
        accepted = ", ".join(f".{f.value}" for f in allowed)
        raise FileValidationError(
            "unsupported_format",
            f"This endpoint accepts: {accepted}. The uploaded file is .{detected.value}.",
        )

    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext and ext != detected.value:
        raise FileValidationError(
            "extension_mismatch",
            f"File extension .{ext} does not match the detected format .{detected.value}.",
        )

    if detected is FileFormat.PDF and _is_encrypted_pdf(data):
        raise FileValidationError(
            "password_protected",
            "This PDF is password-protected. Please remove the password and re-upload.",
        )

    if detected is FileFormat.DOCX and not _is_valid_docx_zip(data):
        raise FileValidationError(
            "corrupt_docx",
            "The DOCX file appears to be corrupt or not a valid Word document.",
        )

    return detected, hashlib.sha256(data).hexdigest()


def _detect_format(data: bytes) -> FileFormat | None:
    if data.startswith(_PDF_MAGIC):
        return FileFormat.PDF
    if data.startswith(_OLE2_MAGIC):
        # OLE2 container masquerading as DOCX → password-protected. Raise early so the
        # caller can return the password-specific error rather than a generic one.
        raise FileValidationError(
            "password_protected",
            "This Word document is password-protected. Please remove the password and re-upload.",
        )
    if data.startswith(_ZIP_MAGIC):
        return FileFormat.DOCX
    return None


def _is_encrypted_pdf(data: bytes) -> bool:
    # Trailer dict lives near the end of the file; /Encrypt is the signal.
    tail = data[-16384:] if len(data) > 16384 else data
    return b"/Encrypt" in tail


def _is_valid_docx_zip(data: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = set(zf.namelist())
    except zipfile.BadZipFile:
        return False
    return "[Content_Types].xml" in names and any(n.startswith("word/") for n in names)
