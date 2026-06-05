"""Retention cleanup.

Walks GeneratedResume rows past `expires_at`, deletes the files, marks the row
`expired`. Then walks BatchJob rows whose every generated_resume is `expired`
and removes the ZIP. Configurable via `GENERATED_RETENTION_DAYS` (0 disables).

Runs on lifespan startup and on a per-day timer.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import and_, func, select, update

from app.config import get_settings
from app.db import SessionLocal
from app.models.batch_job import BatchJob
from app.models.generated_resume import GeneratedResume

_log = logging.getLogger(__name__)


async def purge_expired() -> dict[str, int]:
    settings = get_settings()
    if settings.generated_retention_days == 0:
        return {"skipped": 1}

    now = datetime.now(timezone.utc)
    deleted_resumes = 0
    deleted_zips = 0

    async with SessionLocal() as session:
        result = await session.execute(
            select(GeneratedResume).where(
                and_(GeneratedResume.expires_at < now, GeneratedResume.status != "expired")
            )
        )
        expired = list(result.scalars().all())

        for g in expired:
            for rel in (g.docx_path, g.pdf_path):
                if rel:
                    full = settings.storage_root / rel
                    if full.exists():
                        try:
                            full.unlink()
                        except OSError as exc:
                            _log.warning("purge_expired: could not delete %s: %s", full, exc)
            g.status = "expired"
            g.docx_path = None
            g.pdf_path = None
            deleted_resumes += 1

        await session.commit()

        # Walk batches whose every generated resume is `expired` and drop the ZIP.
        batches_with_status = await session.execute(
            select(BatchJob.id, BatchJob.output_zip_path).where(BatchJob.output_zip_path.is_not(None))
        )
        for batch_id, zip_rel in batches_with_status.all():
            statuses = await session.execute(
                select(func.count())
                .select_from(GeneratedResume)
                .where(
                    GeneratedResume.batch_job_id == batch_id,
                    GeneratedResume.status != "expired",
                )
            )
            remaining = statuses.scalar_one()
            if remaining == 0:
                full = settings.storage_root / zip_rel
                if full.exists():
                    try:
                        full.unlink()
                    except OSError as exc:
                        _log.warning("purge_expired: could not delete %s: %s", full, exc)
                await session.execute(
                    update(BatchJob).where(BatchJob.id == batch_id).values(output_zip_path=None)
                )
                deleted_zips += 1

        await session.commit()

    if deleted_resumes or deleted_zips:
        _log.info("Cleanup: %s resumes, %s batch zips removed.", deleted_resumes, deleted_zips)
    return {"resumes_expired": deleted_resumes, "batch_zips_deleted": deleted_zips}


async def cleanup_loop() -> None:
    """Background task scheduled by the FastAPI lifespan."""
    settings = get_settings()
    if settings.generated_retention_days == 0:
        return
    while True:
        try:
            await purge_expired()
        except Exception:  # noqa: BLE001 — never let cleanup kill the app loop.
            _log.exception("purge_expired raised; sleeping anyway")
        await asyncio.sleep(settings.cleanup_interval_seconds)
