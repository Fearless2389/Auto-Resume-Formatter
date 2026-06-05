"""Render output filenames per a client's pattern. Edge case #4.

Sanitizes Windows-illegal characters, caps total length at 200 chars, and
appends `-2`, `-3`, ... for collisions within a batch's output set.
"""

from __future__ import annotations

import re
from datetime import datetime

_ILLEGAL_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
_MAX_LENGTH = 200


def render_filename(
    pattern: str,
    *,
    employee_name: str,
    client_name: str,
    when: datetime,
    extension: str,
    taken: set[str] | None = None,
) -> str:
    """Produce a filesystem-safe filename. `taken` is a set of names already used in this batch."""
    first, last = _split_name(employee_name)
    tokens = {
        "FirstName": first,
        "LastName": last,
        "ClientName": _condense(client_name),
        "YYYYMMDD": when.strftime("%Y%m%d"),
        "YYYY": when.strftime("%Y"),
        "MM": when.strftime("%m"),
        "DD": when.strftime("%d"),
    }
    base = pattern
    for k, v in tokens.items():
        base = base.replace("{" + k + "}", v)

    base = _sanitize(base)
    # leave room for ".ext"
    max_base = _MAX_LENGTH - len(extension) - 1
    if max_base < 1:
        max_base = 1
    base = base[:max_base] or "resume"

    candidate = f"{base}.{extension}"
    if taken is None or candidate not in taken:
        return candidate

    i = 2
    suffix_room = max_base - 2
    while True:
        suffix = f"-{i}"
        trimmed_base = base[: max_base - len(suffix)] if len(base) + len(suffix) > max_base else base
        candidate = f"{trimmed_base}{suffix}.{extension}"
        if candidate not in taken:
            return candidate
        i += 1
        if i > 9999:  # pathological case, fall back
            return f"{base}-{i}.{extension}"


def _split_name(full: str) -> tuple[str, str]:
    parts = [p for p in full.strip().split() if p]
    if not parts:
        return "", "Unknown"
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], "".join(parts[1:])


def _condense(s: str) -> str:
    return re.sub(r"\s+", "", s)


def _sanitize(s: str) -> str:
    s = _ILLEGAL_CHARS.sub("_", s)
    s = re.sub(r"\s+", "_", s)
    s = re.sub(r"_+", "_", s)
    s = s.strip("._")
    return s
