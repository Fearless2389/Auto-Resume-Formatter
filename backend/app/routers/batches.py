from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import desc, select

from app.config import get_settings
from app.db import DbSession
from app.models.batch_job import BatchJob
from app.models.employee import Employee
from app.models.generated_resume import GeneratedResume
from app.models.template import Template
from app.schemas.batch import BatchCreate, BatchRead, GeneratedRead
from app.tasks.generate_batch import generate_batch

router = APIRouter(prefix="/api/batches", tags=["batches"])


@router.post("", status_code=202, response_model=BatchRead)
async def create_batch(
    payload: BatchCreate,
    background_tasks: BackgroundTasks,
    db: DbSession,
) -> BatchJob:
    # Edge #12: idempotency.
    if payload.client_request_id:
        existing = await db.execute(
            select(BatchJob).where(BatchJob.client_request_id == payload.client_request_id)
        )
        prior = existing.scalar_one_or_none()
        if prior is not None:
            return prior

    template = await db.get(Template, payload.template_id)
    if template is None:
        raise HTTPException(404, detail={"code": "template_not_found", "message": "Template does not exist."})
    if template.status != "ready":
        raise HTTPException(
            409,
            detail={
                "code": "template_not_ready",
                "message": f"Template status is '{template.status}'. Confirm placeholders before generating.",
            },
        )

    emp_rows = await db.execute(select(Employee).where(Employee.id.in_(payload.employee_ids)))
    employees = list(emp_rows.scalars().all())
    if len(employees) != len(payload.employee_ids):
        raise HTTPException(
            400,
            detail={"code": "unknown_employees", "message": "One or more employee_ids do not exist."},
        )
    not_ready = [str(e.id) for e in employees if e.parse_status != "ready"]
    if not_ready:
        raise HTTPException(
            409,
            detail={
                "code": "employees_not_ready",
                "message": f"These employees aren't parsed yet: {not_ready}",
            },
        )

    batch = BatchJob(
        id=uuid.uuid4(),
        template_id=template.id,
        employee_ids=list(payload.employee_ids),
        client_request_id=payload.client_request_id,
        status="queued",
        total=len(payload.employee_ids),
        generate_pdf=payload.generate_pdf,
    )
    db.add(batch)
    await db.commit()
    await db.refresh(batch)

    background_tasks.add_task(generate_batch, batch.id)
    return batch


@router.get("", response_model=list[BatchRead])
async def list_batches(db: DbSession) -> list[BatchJob]:
    result = await db.execute(select(BatchJob).order_by(desc(BatchJob.created_at)))
    return list(result.scalars().all())


@router.get("/{batch_id}", response_model=BatchRead)
async def get_batch(batch_id: uuid.UUID, db: DbSession) -> BatchJob:
    batch = await db.get(BatchJob, batch_id)
    if batch is None:
        raise HTTPException(404, detail={"code": "not_found", "message": "Batch not found."})
    return batch


@router.get("/{batch_id}/resumes", response_model=list[GeneratedRead])
async def list_batch_resumes(batch_id: uuid.UUID, db: DbSession) -> list[GeneratedResume]:
    result = await db.execute(
        select(GeneratedResume)
        .where(GeneratedResume.batch_job_id == batch_id)
        .order_by(GeneratedResume.filename)
    )
    return list(result.scalars().all())


@router.get("/{batch_id}/download")
async def download_batch_zip(batch_id: uuid.UUID, db: DbSession) -> FileResponse:
    batch = await db.get(BatchJob, batch_id)
    if batch is None or not batch.output_zip_path:
        raise HTTPException(404, detail={"code": "zip_unavailable", "message": "Batch ZIP not available."})
    full = get_settings().storage_root / batch.output_zip_path
    if not full.exists():
        raise HTTPException(404, detail={"code": "zip_missing", "message": "Batch ZIP was deleted."})
    return FileResponse(path=str(full), media_type="application/zip", filename=f"batch-{batch_id}.zip")
