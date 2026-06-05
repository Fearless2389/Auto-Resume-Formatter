"""Named-entity diff: catch the LLM inventing facts not in the source resume.

Heuristic by design. Looks for:
  * Years (4-digit, 1900-2099) — most reliable hallucination signal.
  * Capitalized multi-word phrases (likely proper nouns: companies, certifications).
  * Numeric quantities with year/percent units.

For each found token, checks whether a normalized match exists anywhere in the
flattened source `parsed_data`. Anything in the rendered output that's not in
the source is reported. False positives on phrasing variation are documented;
tuning normalization is part of M18 polish.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel


class HallucinationFinding(BaseModel):
    category: str  # "year" | "proper_noun" | "number_unit"
    value: str
    context: str


class HallucinationReport(BaseModel):
    findings: list[HallucinationFinding] = []

    @property
    def is_clean(self) -> bool:
        return not self.findings


_YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
# Proper nouns: 2+ capitalized tokens on the same line (don't span newlines).
_PROPER_NOUN_RE = re.compile(r"\b[A-Z][a-zA-Z&.\-]+(?:[ \t]+[A-Z][a-zA-Z&.\-]+)+\b")
# Numeric quantities. `%` is not a word char so we don't anchor with trailing \b.
_NUMBER_UNIT_RE = re.compile(r"\b\d{1,4}(?:\.\d+)?\s*(?:years?|yrs?|months?|%)", re.IGNORECASE)

_SECTION_LABEL_STOPLIST = {
    "professional summary",
    "technical skills",
    "work experience",
    "professional experience",
    "education",
    "certifications",
    "summary",
    "skills",
    "experience",
}


def check_for_hallucinations(rendered_text: str, parsed_data: dict[str, Any]) -> HallucinationReport:
    source = _normalize(_flatten(parsed_data))
    findings: list[HallucinationFinding] = []

    for m in _YEAR_RE.finditer(rendered_text):
        token = m.group(0)
        if token not in source:
            findings.append(
                HallucinationFinding(category="year", value=token, context=_context(rendered_text, m.start()))
            )

    seen_phrases: set[str] = set()
    for m in _PROPER_NOUN_RE.finditer(rendered_text):
        phrase = m.group(0).strip()
        norm = _normalize(phrase)
        if norm in seen_phrases or norm in _SECTION_LABEL_STOPLIST:
            continue
        seen_phrases.add(norm)
        if norm not in source:
            findings.append(
                HallucinationFinding(
                    category="proper_noun", value=phrase, context=_context(rendered_text, m.start())
                )
            )

    for m in _NUMBER_UNIT_RE.finditer(rendered_text):
        token = _normalize(m.group(0))
        if token not in source:
            findings.append(
                HallucinationFinding(
                    category="number_unit", value=m.group(0), context=_context(rendered_text, m.start())
                )
            )

    return HallucinationReport(findings=findings)


def _flatten(data: Any) -> str:
    parts: list[str] = []

    def walk(v: Any) -> None:
        if v is None:
            return
        if isinstance(v, str):
            parts.append(v)
        elif isinstance(v, (int, float)):
            parts.append(str(v))
        elif isinstance(v, list):
            for item in v:
                walk(item)
        elif isinstance(v, dict):
            for val in v.values():
                walk(val)

    walk(data)
    return " ".join(parts)


def _normalize(s: str) -> str:
    s = s.lower()
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _context(text: str, idx: int, span: int = 40) -> str:
    start = max(0, idx - span)
    end = min(len(text), idx + span)
    snippet = text[start:end].replace("\n", " ")
    return snippet.strip()
