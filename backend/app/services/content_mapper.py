"""Map an employee's parsed_data into the template's placeholder schema.

Anti-hallucination policy:
  * One focused LLM call per placeholder.
  * Prompt passes ONLY the relevant subset of parsed_data plus the slot's
    type, caps, and the missing-field policy.
  * Dates, employer names, certification names and numbers pass through
    unchanged — the LLM only re-shapes/condenses.
  * The HallucinationChecker (M8) is the enforcement teeth that runs after
    rendering and fails the resume if drift is detected.

For M6/M7 the rendered marker is a single string. List-type placeholders
produce a comma/newline-joined string. Richer per-bullet rendering can land
later without changing this interface.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field

from app.services.ai import LLMClient


class _StringValue(BaseModel):
    value: str | None = Field(default=None)


class _ListValue(BaseModel):
    items: list[str] = Field(default_factory=list)


_SYSTEM_PROMPT = (
    "You fill placeholder slots in a resume template. You ONLY use facts present in "
    "the employee data provided. You NEVER invent skills, employers, dates, "
    "certifications, or quantitative claims. If a fact is missing, return null. "
    "Keep professional tone. Preserve exact employer names, dates, certification "
    "names, and numbers."
)


async def map_employee_to_template(
    *,
    parsed_data: dict[str, Any],
    placeholder_schema: dict[str, dict],
    missing_field_policy: str,
    missing_field_custom_text: str | None,
    llm: LLMClient,
    reviewer_note: str | None = None,
) -> dict[str, str]:
    """Return a context dict mapping each placeholder name to its rendered string."""
    context: dict[str, str] = {}
    for name, spec in placeholder_schema.items():
        ptype = spec.get("type") or "string"
        section_label = spec.get("section_label") or name.replace("_", " ").title()
        max_chars = spec.get("max_chars")
        max_items = spec.get("max_items")

        subset = _select_relevant_subset(parsed_data, name, section_label, ptype)

        if not _subset_has_content(subset):
            context[name] = _missing_value(missing_field_policy, missing_field_custom_text)
            continue

        try:
            if ptype == "list[string]":
                value = await _ask_for_list(
                    llm,
                    name=name,
                    section_label=section_label,
                    subset=subset,
                    max_items=max_items,
                    max_chars=max_chars,
                    reviewer_note=reviewer_note,
                )
                context[name] = _join_list(value, max_items=max_items, max_chars=max_chars)
            else:
                value = await _ask_for_string(
                    llm,
                    name=name,
                    section_label=section_label,
                    subset=subset,
                    max_chars=max_chars,
                    reviewer_note=reviewer_note,
                )
                context[name] = _trim_value(value, max_chars=max_chars)
        except Exception:  # noqa: BLE001 — fall back to missing-field rendering on any failure
            context[name] = _missing_value(missing_field_policy, missing_field_custom_text)

    return context


def _select_relevant_subset(
    parsed_data: dict[str, Any],
    name: str,
    section_label: str,
    ptype: str,
) -> dict[str, Any]:
    """Pull just the parsed_data keys that are likely relevant to this placeholder."""
    name_lc = name.lower()
    label_lc = section_label.lower()
    hints = f"{name_lc} {label_lc}"

    keys: list[str] = []
    if "skill" in hints:
        keys.append("skills")
    if "experience" in hints or "history" in hints or "employ" in hints:
        keys.append("experience")
    if "education" in hints or "academic" in hints:
        keys.append("education")
    if "certif" in hints or "license" in hints:
        keys.append("certifications")
    if "summary" in hints or "profile" in hints or "objective" in hints or "about" in hints:
        keys.extend(["summary", "experience", "skills"])

    if not keys:
        # Fall back to the whole record (minus contact fields) so the LLM has context.
        return {k: v for k, v in parsed_data.items() if k not in ("name", "email", "phone", "location")}

    return {k: parsed_data.get(k) for k in keys if k in parsed_data}


def _subset_has_content(subset: dict[str, Any]) -> bool:
    for v in subset.values():
        if v in (None, "", [], {}):
            continue
        return True
    return False


async def _ask_for_string(
    llm: LLMClient,
    *,
    name: str,
    section_label: str,
    subset: dict[str, Any],
    max_chars: int | None,
    reviewer_note: str | None,
) -> str | None:
    cap_clause = f" Hard limit: {max_chars} characters." if max_chars else ""
    note_clause = f" Reviewer note: {reviewer_note}" if reviewer_note else ""
    prompt = (
        f"Fill the '{name}' placeholder (section: {section_label}). "
        f"Type: string.{cap_clause}{note_clause} "
        f"Use ONLY facts in the JSON below. Do not invent. If insufficient information, return null.\n\n"
        f"Employee data subset:\n{json.dumps(subset, indent=2, default=str)}"
    )
    result = await llm.extract_structured(prompt, _StringValue, system=_SYSTEM_PROMPT, retries=1)
    return result.value


async def _ask_for_list(
    llm: LLMClient,
    *,
    name: str,
    section_label: str,
    subset: dict[str, Any],
    max_items: int | None,
    max_chars: int | None,
    reviewer_note: str | None,
) -> list[str]:
    item_cap = f" Maximum {max_items} items." if max_items else ""
    char_cap = f" Total output ≤ {max_chars} characters." if max_chars else ""
    note_clause = f" Reviewer note: {reviewer_note}" if reviewer_note else ""
    prompt = (
        f"Fill the '{name}' placeholder (section: {section_label}). "
        f"Type: list of strings.{item_cap}{char_cap}{note_clause} "
        f"Use ONLY facts in the JSON below. Do not invent. Return an empty list if insufficient information.\n\n"
        f"Employee data subset:\n{json.dumps(subset, indent=2, default=str)}"
    )
    result = await llm.extract_structured(prompt, _ListValue, system=_SYSTEM_PROMPT, retries=1)
    return result.items


def _trim_value(value: str | None, *, max_chars: int | None) -> str:
    if not value:
        return ""
    if max_chars and len(value) > max_chars:
        return value[: max_chars - 1].rstrip() + "…"
    return value


def _join_list(items: list[str], *, max_items: int | None, max_chars: int | None) -> str:
    items = [str(it).strip() for it in items if it and str(it).strip()]
    if max_items:
        items = items[:max_items]
    joined = ", ".join(items)
    if max_chars and len(joined) > max_chars:
        joined = joined[: max_chars - 1].rstrip() + "…"
    return joined


def _missing_value(policy: str, custom_text: str | None) -> str:
    if policy == "skip_section":
        return ""
    if policy == "blank":
        return ""
    if policy == "dash":
        return "—"
    if policy == "custom_text":
        return custom_text or ""
    return ""
