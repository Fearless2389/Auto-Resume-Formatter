from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, UploadFile
from sqlalchemy import desc, select

from app.config import get_settings
from app.db import DbSession
from app.models.client import Client
from app.models.template import Template
from app.schemas.template import (
    TemplateConfirmRequest,
    TemplateListItem,
    TemplateRead,
    TemplateUploadResponse,
)
from app.services.duplicate_checker import find_by_hash
from app.services.file_validator import (
    ALLOWED_TEMPLATE_FORMATS,
    FileValidationError,
    validate_upload,
)
from app.services.storage import safe_write_bytes
from app.services.template_engine import insert_placeholder_markers
from app.tasks.prep_template import prep_template

router = APIRouter(prefix="/api/templates", tags=["templates"])


@router.post("", status_code=202, response_model=TemplateUploadResponse)
async def upload_template(
    background_tasks: BackgroundTasks,
    db: DbSession,
    file: UploadFile,
    client_id: uuid.UUID = Form(...),
    name: str = Form(...),
) -> TemplateUploadResponse:
    settings = get_settings()

    client = await db.get(Client, client_id)
    if client is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "client_not_found", "message": "client_id does not exist."},
        )

    data = await file.read()
    try:
        fmt, file_hash = validate_upload(
            data,
            file.filename or "",
            allowed=ALLOWED_TEMPLATE_FORMATS,
            max_bytes=settings.max_upload_bytes,
        )
    except FileValidationError as exc:
        raise HTTPException(status_code=400, detail={"code": exc.code, "message": exc.message}) from None

    existing = await find_by_hash(db, Template, "original_file_hash", file_hash)
    if existing is not None:
        return TemplateUploadResponse(
            id=existing.id,
            duplicate=True,
            status=existing.status,  # type: ignore[arg-type]
        )

    template_id = uuid.uuid4()
    relative_path = f"templates/{template_id}.{fmt.value}"
    target = settings.storage_root / relative_path
    await safe_write_bytes(target, data)

    template = Template(
        id=template_id,
        client_id=client_id,
        name=name[:255],
        original_docx_path=relative_path,
        original_file_hash=file_hash,
        status="pending_prep",
    )
    db.add(template)
    await db.commit()

    background_tasks.add_task(prep_template, template_id)
    return TemplateUploadResponse(id=template.id, duplicate=False, status="pending_prep")


@router.get("", response_model=list[TemplateListItem])
async def list_templates(db: DbSession, client_id: uuid.UUID | None = None) -> list[Template]:
    stmt = select(Template).order_by(desc(Template.created_at))
    if client_id is not None:
        stmt = stmt.where(Template.client_id == client_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/{template_id}", response_model=TemplateRead)
async def get_template(template_id: uuid.UUID, db: DbSession) -> Template:
    template = await db.get(Template, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Template not found."})
    return template


@router.post("/{template_id}/confirm", response_model=TemplateRead)
async def confirm_template(
    template_id: uuid.UUID,
    payload: TemplateConfirmRequest,
    db: DbSession,
) -> Template:
    settings = get_settings()
    template = await db.get(Template, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Template not found."})

    # Edge case #9: never modify a template that's currently in use by a batch.
    if template.locked_by_batch_id is not None:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "template_locked",
                "message": "Template is in use by an active batch. Try again after the batch completes.",
            },
        )

    if template.status not in ("awaiting_confirmation", "ready", "failed"):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "not_ready_for_confirmation",
                "message": f"Template status is '{template.status}'; wait for analysis to complete.",
            },
        )

    if not payload.placeholder_schema:
        raise HTTPException(
            status_code=400,
            detail={"code": "empty_schema", "message": "placeholder_schema must contain at least one entry."},
        )

    if payload.missing_field_policy == "custom_text" and not payload.missing_field_custom_text:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "missing_custom_text",
                "message": "missing_field_custom_text is required when policy is 'custom_text'.",
            },
        )

    try:
        original_data = (settings.storage_root / template.original_docx_path).read_bytes()
        prepped_bytes = insert_placeholder_markers(original_data, payload.placeholder_schema)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=500,
            detail={"code": "original_missing", "message": "Original template file is missing from storage."},
        ) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=400,
            detail={"code": "rewrite_failed", "message": f"Could not rewrite template with markers: {exc}"},
        ) from exc

    prepped_path = f"templates/{template_id}.prepped.docx"
    await safe_write_bytes(settings.storage_root / prepped_path, prepped_bytes)

    template.placeholder_schema = payload.placeholder_schema
    template.missing_field_policy = payload.missing_field_policy
    template.missing_field_custom_text = payload.missing_field_custom_text
    template.prepped_docx_path = prepped_path
    template.status = "ready"
    template.error = None
    await db.commit()
    await db.refresh(template)
    return template
