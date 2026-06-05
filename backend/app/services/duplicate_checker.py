"""Duplicate detection by SHA-256 file hash (edge case #11).

Generic enough to apply to employees (`raw_file_hash`) and templates
(`original_file_hash`). Returns the existing row or None.
"""

from __future__ import annotations

from typing import TypeVar

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Base

T = TypeVar("T", bound=Base)


async def find_by_hash(
    db: AsyncSession,
    model: type[T],
    hash_column: str,
    file_hash: str,
) -> T | None:
    column = getattr(model, hash_column)
    stmt = select(model).where(column == file_hash)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()
