from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse

from app.config import get_settings
from app.db import DbSession
from app.models.generated_resume import GeneratedResume
from app.schemas.batch import GeneratedRead, RegenerateRequest
from app.tasks.regenerate_one import regenerate_one

router = APIRouter(prefix="/api/generated", tags=["generated"])


@router.get("/{generated_id}", response_model=GeneratedRead)
async def get_generated(generated_id: uuid.UUID, db: DbSession) -> GeneratedResume:
    g = await db.get(GeneratedResume, generated_id)
    if g is None:
        raise HTTPException(404, detail={"code": "not_found", "message": "Generated resume not found."})
    return g


@router.get("/{generated_id}/docx")
async def download_generated_docx(generated_id: uuid.UUID, db: DbSession) -> FileResponse:
    g = await db.get(GeneratedResume, generated_id)
    if g is None or not g.docx_path:
        raise HTTPException(
            404, detail={"code": "docx_unavailable", "message": "DOCX not available for this resume."}
        )
    full = get_settings().storage_root / g.docx_path
    if not full.exists():
        raise HTTPException(
            410, detail={"code": "docx_expired", "message": "DOCX file no longer exists on disk."}
        )
    return FileResponse(
        path=str(full),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=g.filename,
    )


@router.get("/{generated_id}/pdf")
async def download_generated_pdf(generated_id: uuid.UUID, db: DbSession) -> FileResponse:
    g = await db.get(GeneratedResume, generated_id)
    if g is None or not g.pdf_path:
        raise HTTPException(
            404, detail={"code": "pdf_unavailable", "message": "PDF not available for this resume."}
        )
    full = get_settings().storage_root / g.pdf_path
    if not full.exists():
        raise HTTPException(
            410, detail={"code": "pdf_expired", "message": "PDF file no longer exists on disk."}
        )
    pdf_name = g.filename.rsplit(".", 1)[0] + ".pdf"
    return FileResponse(path=str(full), media_type="application/pdf", filename=pdf_name)


@router.post("/{generated_id}/regenerate", status_code=202, response_model=GeneratedRead)
async def regenerate_generated(
    generated_id: uuid.UUID,
    payload: RegenerateRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
) -> GeneratedResume:
    settings = get_settings()
    src = await db.get(GeneratedResume, generated_id)
    if src is None:
        raise HTTPException(404, detail={"code": "not_found", "message": "Source resume not found."})
    if src.status == "expired":
        raise HTTPException(
            409, detail={"code": "source_expired", "message": "Source resume has expired."}
        )

    expires = datetime.now(timezone.utc) + timedelta(days=settings.generated_retention_days or 0)
    new_id = uuid.uuid4()
    new_row = GeneratedResume(
        id=new_id,
        batch_job_id=None,  # standalone regeneration
        employee_id=src.employee_id,
        template_id=src.template_id,
        filename=src.filename,
        status="pending",
        regeneration_note=payload.note,
        regenerated_from_id=src.id,
        expires_at=expires,
    )
    db.add(new_row)
    await db.commit()
    await db.refresh(new_row)

    background_tasks.add_task(regenerate_one, new_id)
    return new_row
