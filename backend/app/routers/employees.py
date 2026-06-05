from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile
from sqlalchemy import desc, select

from app.config import get_settings
from app.db import DbSession
from app.models.employee import Employee
from app.schemas.employee import EmployeeListItem, EmployeeRead, EmployeeUploadResponse
from app.services.duplicate_checker import find_by_hash
from app.services.file_validator import (
    ALLOWED_EMPLOYEE_FORMATS,
    FileValidationError,
    validate_upload,
)
from app.services.storage import safe_write_bytes
from app.tasks.parse_resume import parse_resume

router = APIRouter(prefix="/api/employees", tags=["employees"])


@router.post("", status_code=202, response_model=EmployeeUploadResponse)
async def upload_employee(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    db: DbSession,
) -> EmployeeUploadResponse:
    settings = get_settings()
    data = await file.read()

    try:
        fmt, file_hash = validate_upload(
            data,
            file.filename or "",
            allowed=ALLOWED_EMPLOYEE_FORMATS,
            max_bytes=settings.max_upload_bytes,
        )
    except FileValidationError as exc:
        raise HTTPException(status_code=400, detail={"code": exc.code, "message": exc.message}) from None

    existing = await find_by_hash(db, Employee, "raw_file_hash", file_hash)
    if existing is not None:
        return EmployeeUploadResponse(
            id=existing.id,
            duplicate=True,
            parse_status=existing.parse_status,  # type: ignore[arg-type]
        )

    employee_id = uuid.uuid4()
    relative_path = f"employees/{employee_id}.{fmt.value}"
    target = settings.storage_root / relative_path
    await safe_write_bytes(target, data)

    default_name = (file.filename or "Untitled").rsplit(".", 1)[0][:255] or "Untitled"
    employee = Employee(
        id=employee_id,
        name=default_name,
        raw_file_path=relative_path,
        raw_file_format=fmt.value,
        raw_file_hash=file_hash,
        parse_status="pending",
    )
    db.add(employee)
    await db.commit()

    background_tasks.add_task(parse_resume, employee_id)
    return EmployeeUploadResponse(id=employee.id, duplicate=False, parse_status="pending")


@router.get("", response_model=list[EmployeeListItem])
async def list_employees(db: DbSession) -> list[Employee]:
    stmt = select(Employee).order_by(desc(Employee.created_at))
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/{employee_id}", response_model=EmployeeRead)
async def get_employee(employee_id: uuid.UUID, db: DbSession) -> Employee:
    employee = await db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Employee not found."})
    return employee


@router.post("/{employee_id}/reparse", status_code=202, response_model=EmployeeUploadResponse)
async def reparse_employee(
    employee_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: DbSession,
) -> EmployeeUploadResponse:
    employee = await db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Employee not found."})
    employee.parse_status = "pending"
    employee.parse_error = None
    await db.commit()
    background_tasks.add_task(parse_resume, employee_id)
    return EmployeeUploadResponse(id=employee.id, duplicate=False, parse_status="pending")
