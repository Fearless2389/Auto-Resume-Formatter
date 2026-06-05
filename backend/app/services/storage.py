"""Filesystem helpers, including OneDrive-aware safe writes (edge case #15)."""

from __future__ import annotations

import asyncio
import errno
from pathlib import Path

from app.config import get_settings

_RETRY_DELAYS_SECONDS = (0.1, 0.3, 0.9)


def _is_sharing_violation(exc: OSError) -> bool:
    # Windows error 32: "The process cannot access the file because it is being
    # used by another process." Most commonly seen during OneDrive sync writes.
    return getattr(exc, "winerror", None) == 32 or exc.errno == errno.EACCES


async def safe_write_bytes(path: Path, data: bytes) -> None:
    """Write data to path, tolerating transient OneDrive file locks."""
    path.parent.mkdir(parents=True, exist_ok=True)
    last_exc: OSError | None = None
    for delay in (0.0, *_RETRY_DELAYS_SECONDS):
        if delay:
            await asyncio.sleep(delay)
        try:
            await asyncio.to_thread(path.write_bytes, data)
            return
        except OSError as exc:
            if not _is_sharing_violation(exc):
                raise
            last_exc = exc
    assert last_exc is not None
    raise last_exc


def storage_subdir(*parts: str) -> Path:
    root = get_settings().storage_root
    sub = root.joinpath(*parts)
    sub.mkdir(parents=True, exist_ok=True)
    return sub


def disk_free_bytes(path: Path) -> int:
    import shutil

    return shutil.disk_usage(path).free
