from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

BatchStatus = Literal["queued", "running", "completed", "failed", "partial"]
GeneratedStatus = Literal["pending", "rendering", "ready", "failed", "expired"]


class BatchCreate(BaseModel):
    template_id: uuid.UUID
    employee_ids: list[uuid.UUID] = Field(min_length=1)
    generate_pdf: bool = False
    client_request_id: str | None = Field(default=None, max_length=128)


class BatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    template_id: uuid.UUID
    employee_ids: list[uuid.UUID]
    status: BatchStatus
    total: int
    completed: int
    failed: int
    generate_pdf: bool
    output_zip_path: str | None
    error: str | None
    created_at: datetime
    completed_at: datetime | None


class GeneratedRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    batch_job_id: uuid.UUID | None
    employee_id: uuid.UUID
    template_id: uuid.UUID
    filename: str
    status: GeneratedStatus
    docx_path: str | None
    pdf_path: str | None
    hallucination_report: dict | None
    error: str | None
    regeneration_note: str | None
    regenerated_from_id: uuid.UUID | None
    expires_at: datetime
    created_at: datetime


class RegenerateRequest(BaseModel):
    note: str | None = Field(default=None, max_length=2000)
