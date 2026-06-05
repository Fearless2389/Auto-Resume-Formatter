from __future__ import annotations

import io

from docx import Document

from app.services.file_validator import FileFormat
from app.services.resume_parser import extract_text


def _build_docx(paragraphs: list[str], table_cells: list[list[str]] | None = None) -> bytes:
    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    if table_cells:
        table = doc.add_table(rows=len(table_cells), cols=len(table_cells[0]))
        for r, row in enumerate(table_cells):
            for c, val in enumerate(row):
                table.cell(r, c).text = val
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_extract_docx_returns_concatenated_text() -> None:
    data = _build_docx(["Jane Doe", "Senior Engineer", "Acme Corp 2020-2024"])
    out = extract_text(data, FileFormat.DOCX)
    assert "Jane Doe" in out
    assert "Senior Engineer" in out
    assert "Acme Corp" in out


def test_extract_docx_includes_table_cells() -> None:
    data = _build_docx(["Header line"], table_cells=[["Skill", "Python"], ["Skill", "AWS"]])
    out = extract_text(data, FileFormat.DOCX)
    assert "Header line" in out
    assert "Python" in out
    assert "AWS" in out


def test_extract_docx_skips_empty_paragraphs() -> None:
    data = _build_docx(["", "Real text", ""])
    out = extract_text(data, FileFormat.DOCX)
    assert out.strip() == "Real text"
