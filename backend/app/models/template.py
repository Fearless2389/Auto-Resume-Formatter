from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func, update
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.services import startup_recovery


class Template(Base):
    __tablename__ = "template"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("client.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    original_docx_path: Mapped[str] = mapped_column(String(512), nullable=False)
    original_file_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True, unique=True, index=True
    )
    prepped_docx_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    suggested_schema: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    placeholder_schema: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    missing_field_policy: Mapped[str] = mapped_column(String(32), nullable=False, default="dash")
    missing_field_custom_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    template_warnings: Mapped[list[dict] | None] = mapped_column(JSONB, nullable=True)
    locked_by_batch_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending_prep", index=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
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
async def _recover_analyzing_templates(session: AsyncSession) -> dict[str, int]:
    """Mark in-flight template analysis as failed after server restart (edge #5)."""
    result = await session.execute(
        update(Template)
        .where(Template.status == "analyzing")
        .values(status="failed", error="interrupted by server restart")
    )
    return {"templates_analyzing_recovered": result.rowcount or 0}


@startup_recovery.register
async def _release_template_locks(session: AsyncSession) -> dict[str, int]:
    """Release any soft locks held by batches that didn't complete cleanly (edge #5 + #9)."""
    result = await session.execute(
        update(Template)
        .where(Template.locked_by_batch_id.is_not(None))
        .values(locked_by_batch_id=None)
    )
    return {"template_locks_released": result.rowcount or 0}
