"""DOCX manipulation: prepped-template rewriting (M6) and final rendering (M7)."""

from __future__ import annotations

import io
from pathlib import Path

from docx import Document
from docxtpl import DocxTemplate


def insert_placeholder_markers(
    original_data: bytes,
    placeholder_schema: dict[str, dict],
) -> bytes:
    """Insert `{{ placeholder }}` markers into the DOCX at the indexed paragraphs.

    For each placeholder, the paragraph at `paragraph_index` is replaced with the
    Jinja marker while preserving the paragraph's original style. List-type
    placeholders are rendered as a comma-joined string in M6; richer list
    rendering (bullets) is a v2 enhancement.
    """
    doc = Document(io.BytesIO(original_data))
    paragraphs = list(doc.paragraphs)

    for name, spec in placeholder_schema.items():
        idx = spec.get("paragraph_index")
        if idx is None or idx < 0 or idx >= len(paragraphs):
            continue
        marker = "{{ " + name + " }}"
        _replace_paragraph_text(paragraphs[idx], marker)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _replace_paragraph_text(paragraph, new_text: str) -> None:
    # Clear existing runs while preserving the first run's formatting.
    if paragraph.runs:
        for run in paragraph.runs[1:]:
            run.text = ""
        paragraph.runs[0].text = new_text
    else:
        paragraph.add_run(new_text)


def render_template(prepped_docx_path: Path, context: dict) -> bytes:
    """Render the prepped template against a context dict using docxtpl."""
    tpl = DocxTemplate(str(prepped_docx_path))
    tpl.render(context)
    buf = io.BytesIO()
    tpl.save(buf)
    return buf.getvalue()
