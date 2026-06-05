from __future__ import annotations

import hashlib
import io
import zipfile

import pytest

from app.services.file_validator import (
    ALLOWED_EMPLOYEE_FORMATS,
    ALLOWED_TEMPLATE_FORMATS,
    FileFormat,
    FileValidationError,
    validate_upload,
)

MAX = 1024 * 1024


def _make_minimal_docx() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<x/>")
        zf.writestr("word/document.xml", "<x/>")
        zf.writestr("_rels/.rels", "<x/>")
    return buf.getvalue()


def _make_minimal_pdf(encrypted: bool = False) -> bytes:
    body = b"%PDF-1.4\n1 0 obj <<>> endobj\n"
    if encrypted:
        # Real PDFs have /Encrypt in the trailer dictionary near EOF.
        body += b"trailer << /Encrypt 1 0 R >>\n"
    body += b"%%EOF\n"
    return body


def test_pdf_valid_returns_pdf_format_and_hash() -> None:
    data = _make_minimal_pdf()
    fmt, h = validate_upload(data, "resume.pdf", allowed=ALLOWED_EMPLOYEE_FORMATS, max_bytes=MAX)
    assert fmt is FileFormat.PDF
    assert h == hashlib.sha256(data).hexdigest()


def test_docx_valid_returns_docx_format() -> None:
    data = _make_minimal_docx()
    fmt, _ = validate_upload(data, "template.docx", allowed=ALLOWED_TEMPLATE_FORMATS, max_bytes=MAX)
    assert fmt is FileFormat.DOCX


def test_empty_file_rejected() -> None:
    with pytest.raises(FileValidationError) as exc:
        validate_upload(b"", "resume.pdf", allowed=ALLOWED_EMPLOYEE_FORMATS, max_bytes=MAX)
    assert exc.value.code == "empty_file"


def test_too_large_rejected() -> None:
    data = b"%PDF-1.4\n" + b"x" * 5000
    with pytest.raises(FileValidationError) as exc:
        validate_upload(data, "r.pdf", allowed=ALLOWED_EMPLOYEE_FORMATS, max_bytes=100)
    assert exc.value.code == "too_large"


def test_unsupported_format_rejected() -> None:
    with pytest.raises(FileValidationError) as exc:
        validate_upload(b"not a real file", "r.pdf", allowed=ALLOWED_EMPLOYEE_FORMATS, max_bytes=MAX)
    assert exc.value.code == "unsupported_format"


def test_extension_mismatch_rejected() -> None:
    data = _make_minimal_pdf()
    with pytest.raises(FileValidationError) as exc:
        validate_upload(data, "resume.docx", allowed=ALLOWED_EMPLOYEE_FORMATS, max_bytes=MAX)
    assert exc.value.code == "extension_mismatch"


def test_pdf_password_protected_detected() -> None:
    data = _make_minimal_pdf(encrypted=True)
    with pytest.raises(FileValidationError) as exc:
        validate_upload(data, "r.pdf", allowed=ALLOWED_EMPLOYEE_FORMATS, max_bytes=MAX)
    assert exc.value.code == "password_protected"


def test_docx_password_protected_detected() -> None:
    ole2 = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100
    with pytest.raises(FileValidationError) as exc:
        validate_upload(ole2, "r.docx", allowed=ALLOWED_TEMPLATE_FORMATS, max_bytes=MAX)
    assert exc.value.code == "password_protected"


def test_docx_pdf_disallowed_when_not_in_allowed_list() -> None:
    data = _make_minimal_pdf()
    with pytest.raises(FileValidationError) as exc:
        validate_upload(data, "t.pdf", allowed=ALLOWED_TEMPLATE_FORMATS, max_bytes=MAX)
    assert exc.value.code == "unsupported_format"


def test_corrupt_docx_rejected() -> None:
    bad_zip = b"PK\x03\x04" + b"this is not a real zip"
    with pytest.raises(FileValidationError) as exc:
        validate_upload(bad_zip, "r.docx", allowed=ALLOWED_TEMPLATE_FORMATS, max_bytes=MAX)
    assert exc.value.code == "corrupt_docx"
