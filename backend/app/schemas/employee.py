"""Pydantic shapes for the parsed_data JSONB column + API responses."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ExperienceItem(BaseModel):
    title: str | None = None
    company: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    location: str | None = None
    bullets: list[str] = Field(default_factory=list)


class EducationItem(BaseModel):
    degree: str | None = None
    institution: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    details: str | None = None


class EmployeeData(BaseModel):
    """Canonical shape of `employee.parsed_data` JSONB."""

    name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)


ParseStatus = Literal["pending", "parsing", "ready", "failed"]


class EmployeeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str | None
    phone: str | None
    location: str | None
    raw_file_format: str
    raw_text_length: int | None
    parsed_data: EmployeeData | None
    parse_status: ParseStatus
    parse_error: str | None
    created_at: datetime
    updated_at: datetime


class EmployeeListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str | None
    parse_status: ParseStatus
    parse_error: str | None
    created_at: datetime


class EmployeeUploadResponse(BaseModel):
    id: uuid.UUID
    duplicate: bool
    parse_status: ParseStatus
