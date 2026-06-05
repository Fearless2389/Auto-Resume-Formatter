"""Startup recovery for transient row states left behind by a server restart.

Edge case #5. Each model module that introduces transient states registers a
recovery callback here. On lifespan startup the registry is drained, all
callbacks run inside one transaction, and a summary is returned for logging
and the /api/health/recovery endpoint.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.db import SessionLocal

_log = logging.getLogger(__name__)

RecoveryCallback = Callable[[AsyncSession], Awaitable[dict[str, int]]]

_callbacks: list[RecoveryCallback] = []
_last_summary: dict[str, int] = {}


def register(callback: RecoveryCallback) -> RecoveryCallback:
    """Decorator/function that registers a recovery callback.

    Each callback receives an AsyncSession and returns a dict of
    `metric_name -> rows_updated`. Keep callbacks idempotent.
    """
    _callbacks.append(callback)
    return callback


async def run() -> dict[str, int]:
    """Run every registered recovery callback inside a single transaction."""
    global _last_summary
    summary: dict[str, int] = {}
    if not _callbacks:
        _last_summary = summary
        return summary

    async with SessionLocal() as session:
        for cb in _callbacks:
            try:
                result = await cb(session)
            except Exception:  # noqa: BLE001 — we deliberately tolerate one bad callback.
                _log.exception("startup recovery callback %s failed", cb.__qualname__)
                continue
            for k, v in result.items():
                summary[k] = summary.get(k, 0) + v
        await session.commit()

    if any(v for v in summary.values()):
        _log.warning("startup recovery: %s", summary)
    _last_summary = summary
    return summary


def last_summary() -> dict[str, int]:
    return dict(_last_summary)
