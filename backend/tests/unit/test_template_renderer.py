from __future__ import annotations

import io

from docx import Document
from docxtpl import DocxTemplate

from app.services.template_engine import insert_placeholder_markers


def _build_template_docx() -> bytes:
    """Two sections: a heading paragraph followed by a body paragraph each."""
    doc = Document()
    h1 = doc.add_paragraph("Professional Summary")
    h1.style = doc.styles["Heading 1"]
    doc.add_paragraph("Original summary body to be replaced.")
    h2 = doc.add_paragraph("Technical Skills")
    h2.style = doc.styles["Heading 1"]
    doc.add_paragraph("Original skills list to be replaced.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_insert_placeholder_markers_replaces_body_at_index() -> None:
    original = _build_template_docx()
    schema = {
        "summary": {"type": "string", "section_label": "Professional Summary", "paragraph_index": 1},
        "skills": {"type": "list[string]", "section_label": "Technical Skills", "paragraph_index": 3},
    }
    prepped = insert_placeholder_markers(original, schema)

    doc = Document(io.BytesIO(prepped))
    texts = [p.text for p in doc.paragraphs]
    assert "{{ summary }}" in texts
    assert "{{ skills }}" in texts
    assert "Original summary body to be replaced." not in texts
    assert "Original skills list to be replaced." not in texts
    # Headings are preserved.
    assert "Professional Summary" in texts
    assert "Technical Skills" in texts


def test_prepped_docx_renders_via_docxtpl() -> None:
    """The prepped DOCX must be a valid docxtpl input (full round-trip)."""
    import tempfile
    from pathlib import Path

    original = _build_template_docx()
    schema = {
        "summary": {"type": "string", "paragraph_index": 1, "section_label": "Professional Summary"},
        "skills": {"type": "string", "paragraph_index": 3, "section_label": "Technical Skills"},
    }
    prepped = insert_placeholder_markers(original, schema)

    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
        f.write(prepped)
        prepped_path = Path(f.name)

    try:
        tpl = DocxTemplate(str(prepped_path))
        tpl.render({"summary": "Senior engineer with 8 years.", "skills": "Python, FastAPI, AWS"})
        buf = io.BytesIO()
        tpl.save(buf)
        rendered = Document(io.BytesIO(buf.getvalue()))
        texts = [p.text for p in rendered.paragraphs]
        assert "Senior engineer with 8 years." in texts
        assert "Python, FastAPI, AWS" in texts
    finally:
        prepped_path.unlink(missing_ok=True)
