from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, func, update
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.services import startup_recovery


class Employee(Base):
    __tablename__ = "employee"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    raw_file_format: Mapped[str] = mapped_column(String(8), nullable=False)
    raw_file_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True, index=True)
    raw_text_length: Mapped[int | None] = mapped_column(Integer, nullable=True)
    parsed_data: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    parse_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", index=True)
    parse_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


@startup_recovery.register
async def _recover_parsing_employees(session: AsyncSession) -> dict[str, int]:
    """Mark any employees stuck in 'parsing' as failed after a server restart (edge #5)."""
    result = await session.execute(
        update(Employee)
        .where(Employee.parse_status == "parsing")
        .values(parse_status="failed", parse_error="interrupted by server restart")
    )
    return {"employees_parsing_recovered": result.rowcount or 0}
