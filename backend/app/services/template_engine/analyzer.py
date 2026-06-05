"""DOCX template analyzer.

Walks the uploaded template and produces:
  1. A `TemplateStructure` — detected section headings and a peek at the body shape
     of each section. Feeds the placeholder suggester (M6).
  2. A list of `template_warnings`. Edge case #13: track-changes, comments, and
     macros block confirmation. Multi-column / form fields / embedded charts /
     missing heading styles are advisory warnings shown to the user during prep.

This analyzer never raises on a structurally-valid DOCX. It produces warnings
the router/task layer can act on. Hard failures only happen if the file is so
broken we can't read it at all.
"""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field

from docx import Document
from docx.document import Document as DocumentObject


class TemplateAnalysisError(Exception):
    """Could not open the DOCX (corrupt, encrypted, or wrong format)."""


@dataclass
class TemplateSection:
    heading: str
    style_name: str | None
    paragraph_index: int  # location of the heading in the document body
    body_preview: list[str] = field(default_factory=list)


@dataclass
class TemplateWarning:
    code: str
    message: str
    severity: str = "warn"  # "warn" or "block"

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message, "severity": self.severity}


@dataclass
class TemplateStructure:
    sections: list[TemplateSection]
    warnings: list[TemplateWarning]
    total_paragraphs: int

    @property
    def has_blocking_warnings(self) -> bool:
        return any(w.severity == "block" for w in self.warnings)

    def warnings_payload(self) -> list[dict[str, str]]:
        return [w.to_dict() for w in self.warnings]


_HEADING_STYLE_PATTERN = re.compile(r"^Heading\s*\d+$", re.IGNORECASE)


def analyze_template(data: bytes) -> TemplateStructure:
    """Inspect the DOCX. Always returns a TemplateStructure (with warnings)."""
    warnings: list[TemplateWarning] = []

    _inspect_zip_parts(data, warnings)  # macros / comments / charts / etc.
    try:
        doc = Document(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise TemplateAnalysisError(f"Could not open template as DOCX: {exc}") from exc

    _inspect_settings_xml(data, warnings)  # track changes
    _inspect_columns_and_forms(doc, warnings)

    sections = _detect_sections(doc, warnings)

    return TemplateStructure(
        sections=sections,
        warnings=warnings,
        total_paragraphs=len(doc.paragraphs),
    )


def _inspect_zip_parts(data: bytes, warnings: list[TemplateWarning]) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = set(zf.namelist())
    except zipfile.BadZipFile as exc:
        raise TemplateAnalysisError("Template is not a valid DOCX (zip read failed).") from exc

    if "word/vbaProject.bin" in names:
        warnings.append(
            TemplateWarning(
                code="contains_macros",
                message=(
                    "This template contains macros. Please remove the macros (Save As "
                    "Word Document .docx without macros) and re-upload."
                ),
                severity="block",
            )
        )
    if "word/comments.xml" in names:
        warnings.append(
            TemplateWarning(
                code="contains_comments",
                message="Please remove all comments from the template before uploading.",
                severity="block",
            )
        )
    if any(n.startswith("word/charts/") or n.startswith("word/embeddings/") for n in names):
        warnings.append(
            TemplateWarning(
                code="embedded_objects",
                message=(
                    "Template contains embedded charts or objects. These may not render "
                    "correctly in generated outputs."
                ),
            )
        )


def _inspect_settings_xml(data: bytes, warnings: list[TemplateWarning]) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            if "word/settings.xml" not in zf.namelist():
                return
            settings_xml = zf.read("word/settings.xml").decode("utf-8", errors="ignore")
    except Exception:  # noqa: BLE001
        return

    if "<w:trackChanges" in settings_xml or "w:trackChanges/>" in settings_xml:
        warnings.append(
            TemplateWarning(
                code="track_changes_on",
                message=(
                    "Track Changes is enabled on this template. Please accept all changes "
                    "and turn off Track Changes before uploading."
                ),
                severity="block",
            )
        )


def _inspect_columns_and_forms(doc: DocumentObject, warnings: list[TemplateWarning]) -> None:
    body_xml = doc.element.body.xml  # serialized w:body
    # Multi-column section property: <w:cols w:num="2"/>
    if re.search(r'<w:cols[^>]*\bw:num="(\d+)"', body_xml):
        match = re.search(r'<w:cols[^>]*\bw:num="(\d+)"', body_xml)
        try:
            n = int(match.group(1)) if match else 1
        except ValueError:
            n = 1
        if n > 1:
            warnings.append(
                TemplateWarning(
                    code="multi_column",
                    message=(
                        f"This template uses {n}-column layout. Generated outputs may not "
                        "preserve column flow perfectly."
                    ),
                )
            )

    if "<w:formCheckBox" in body_xml or "<w:formFieldData" in body_xml:
        warnings.append(
            TemplateWarning(
                code="form_fields",
                message="Template contains form fields. These should be removed before prep.",
            )
        )


def _detect_sections(doc: DocumentObject, warnings: list[TemplateWarning]) -> list[TemplateSection]:
    sections: list[TemplateSection] = []
    paragraphs = list(doc.paragraphs)

    using_real_heading_styles = any(
        p.style and _HEADING_STYLE_PATTERN.match(p.style.name or "") for p in paragraphs
    )

    if not using_real_heading_styles:
        warnings.append(
            TemplateWarning(
                code="no_heading_styles",
                message=(
                    "Template uses no Word heading styles. Section detection falls back to "
                    "bold/short-line heuristics; please verify the suggested sections."
                ),
            )
        )

    for idx, p in enumerate(paragraphs):
        text = p.text.strip()
        if not text:
            continue
        style_name = p.style.name if p.style else None

        is_heading = False
        if style_name and _HEADING_STYLE_PATTERN.match(style_name or ""):
            is_heading = True
        elif not using_real_heading_styles:
            # Heuristic: short line where every run is bold.
            if len(text) <= 60 and p.runs and all(r.bold for r in p.runs if r.text.strip()):
                is_heading = True

        if is_heading:
            sections.append(
                TemplateSection(
                    heading=text[:200],
                    style_name=style_name,
                    paragraph_index=idx,
                )
            )
            continue

        # Capture a small body preview for the most recent section.
        if sections and len(sections[-1].body_preview) < 3:
            sections[-1].body_preview.append(text[:200])

    return sections
