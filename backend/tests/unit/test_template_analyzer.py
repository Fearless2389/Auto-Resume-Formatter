from __future__ import annotations

import io
import zipfile

from docx import Document

from app.services.template_engine import analyze_template


def _docx_with_styles(headings: list[tuple[str, str]], body: list[str]) -> bytes:
    """Build a DOCX with explicit heading styles and body paragraphs.

    headings: list of (text, style_name) e.g. [("Summary", "Heading 1")]
    """
    doc = Document()
    for text, style in headings:
        p = doc.add_paragraph(text)
        p.style = doc.styles[style]
        for follower in body:
            doc.add_paragraph(follower)
        body = []  # only the first heading gets the body paragraphs after it
    for b in body:
        doc.add_paragraph(b)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _docx_with_bold_headings(headings_and_body: list[tuple[str, bool]]) -> bytes:
    """Build a DOCX where bold short lines act as section headings."""
    doc = Document()
    for text, bold in headings_and_body:
        p = doc.add_paragraph()
        run = p.add_run(text)
        run.bold = bold
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _add_zip_part(data: bytes, name: str, content: bytes) -> bytes:
    """Inject a file into an existing DOCX zip (used to simulate macros, comments, etc.)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(buf, "w") as dst:
        for item in src.infolist():
            dst.writestr(item, src.read(item.filename))
        dst.writestr(name, content)
    return buf.getvalue()


def _replace_zip_part(data: bytes, name: str, content: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(buf, "w") as dst:
        for item in src.infolist():
            if item.filename == name:
                dst.writestr(item, content)
            else:
                dst.writestr(item, src.read(item.filename))
    return buf.getvalue()


def test_analyzer_detects_heading_styles() -> None:
    data = _docx_with_styles(
        [("Professional Summary", "Heading 1"), ("Technical Skills", "Heading 1")],
        ["A paragraph of summary text.", "Bullet style line."],
    )
    result = analyze_template(data)
    headings = [s.heading for s in result.sections]
    assert "Professional Summary" in headings
    assert "Technical Skills" in headings
    assert all(s.style_name and s.style_name.startswith("Heading") for s in result.sections)
    # No "no_heading_styles" warning because we used real styles.
    assert not any(w.code == "no_heading_styles" for w in result.warnings)


def test_analyzer_falls_back_to_bold_heuristic_and_warns() -> None:
    data = _docx_with_bold_headings(
        [
            ("Summary", True),
            ("Years of polyglot engineering experience.", False),
            ("Skills", True),
            ("Python, FastAPI, AWS", False),
        ]
    )
    result = analyze_template(data)
    headings = {s.heading for s in result.sections}
    assert headings == {"Summary", "Skills"}
    assert any(w.code == "no_heading_styles" for w in result.warnings)


def test_analyzer_blocks_on_macros() -> None:
    data = _docx_with_styles([("Summary", "Heading 1")], ["body"])
    data = _add_zip_part(data, "word/vbaProject.bin", b"fake macro")
    result = analyze_template(data)
    macros = [w for w in result.warnings if w.code == "contains_macros"]
    assert len(macros) == 1
    assert macros[0].severity == "block"
    assert result.has_blocking_warnings


def test_analyzer_blocks_on_comments() -> None:
    data = _docx_with_styles([("Summary", "Heading 1")], ["body"])
    data = _add_zip_part(data, "word/comments.xml", b"<x/>")
    result = analyze_template(data)
    assert any(w.code == "contains_comments" and w.severity == "block" for w in result.warnings)


def test_analyzer_blocks_on_track_changes() -> None:
    data = _docx_with_styles([("Summary", "Heading 1")], ["body"])
    # python-docx writes a minimal settings.xml; replace it with one having trackChanges on.
    new_settings = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        b"<w:trackChanges/>"
        b"</w:settings>"
    )
    data = _replace_zip_part(data, "word/settings.xml", new_settings)
    result = analyze_template(data)
    assert any(w.code == "track_changes_on" and w.severity == "block" for w in result.warnings)


def test_analyzer_warns_on_embedded_objects() -> None:
    data = _docx_with_styles([("Summary", "Heading 1")], ["body"])
    data = _add_zip_part(data, "word/charts/chart1.xml", b"<chart/>")
    result = analyze_template(data)
    assert any(w.code == "embedded_objects" for w in result.warnings)
    # embedded_objects is a warn, not a block
    assert not any(w.code == "embedded_objects" and w.severity == "block" for w in result.warnings)
