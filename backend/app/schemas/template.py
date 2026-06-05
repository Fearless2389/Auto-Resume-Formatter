from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MissingFieldPolicy = Literal["skip_section", "blank", "dash", "custom_text"]
TemplateStatus = Literal[
    "pending_prep", "analyzing", "awaiting_confirmation", "ready", "failed"
]


class PlaceholderSpec(BaseModel):
    """One entry in placeholder_schema. Per-field overflow controls + label."""

    type: str = Field(description="One of: string | list[string] | list[ExperienceItem] | list[EducationItem]")
    max_chars: int | None = None
    max_items: int | None = None
    section_label: str | None = None


PlaceholderSchema = dict[str, PlaceholderSpec]


class TemplateWarning(BaseModel):
    code: str
    message: str
    severity: Literal["warn", "block"] = "warn"


class TemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    client_id: uuid.UUID
    name: str
    status: TemplateStatus
    error: str | None
    template_warnings: list[TemplateWarning] | None
    suggested_schema: dict | None
    placeholder_schema: dict | None
    missing_field_policy: MissingFieldPolicy
    missing_field_custom_text: str | None
    locked_by_batch_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class TemplateListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    client_id: uuid.UUID
    name: str
    status: TemplateStatus
    error: str | None
    created_at: datetime


class TemplateUploadResponse(BaseModel):
    id: uuid.UUID
    duplicate: bool
    status: TemplateStatus


class TemplateConfirmRequest(BaseModel):
    placeholder_schema: dict = Field(description="Final per-field spec keyed by placeholder name.")
    missing_field_policy: MissingFieldPolicy = "dash"
    missing_field_custom_text: str | None = None
