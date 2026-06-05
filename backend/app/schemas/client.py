from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.client import DEFAULT_FILENAME_PATTERN


class ClientCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    default_filename_pattern: str = Field(
        default=DEFAULT_FILENAME_PATTERN,
        max_length=255,
        description="Tokens: {LastName} {FirstName} {ClientName} {YYYYMMDD} {YYYY} {MM} {DD}",
    )
    notes: str | None = None


class ClientUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    default_filename_pattern: str | None = Field(default=None, max_length=255)
    notes: str | None = None


class ClientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    default_filename_pattern: str
    notes: str | None
    created_at: datetime
    updated_at: datetime
