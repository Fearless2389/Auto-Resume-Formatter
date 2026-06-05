"""client + template tables.

Revision ID: 0002_client_template
Revises: 0001_employee
Create Date: 2026-06-05
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0002_client_template"
down_revision = "0001_employee"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "client",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column(
            "default_filename_pattern",
            sa.String(255),
            nullable=False,
            server_default="{FirstName}{LastName}_{ClientName}_{YYYYMMDD}",
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("name", name="uq_client_name"),
    )

    op.create_table(
        "template",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "client_id",
            UUID(as_uuid=True),
            sa.ForeignKey("client.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("original_docx_path", sa.String(512), nullable=False),
        sa.Column("original_file_hash", sa.String(64), nullable=True),
        sa.Column("prepped_docx_path", sa.String(512), nullable=True),
        sa.Column("suggested_schema", JSONB(), nullable=True),
        sa.Column("placeholder_schema", JSONB(), nullable=True),
        sa.Column("missing_field_policy", sa.String(32), nullable=False, server_default="dash"),
        sa.Column("missing_field_custom_text", sa.String(255), nullable=True),
        sa.Column("template_warnings", JSONB(), nullable=True),
        sa.Column("locked_by_batch_id", UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending_prep"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("original_file_hash", name="uq_template_original_file_hash"),
    )
    op.create_index("ix_template_client_id", "template", ["client_id"])
    op.create_index("ix_template_original_file_hash", "template", ["original_file_hash"])
    op.create_index("ix_template_status", "template", ["status"])


def downgrade() -> None:
    op.drop_index("ix_template_status", table_name="template")
    op.drop_index("ix_template_original_file_hash", table_name="template")
    op.drop_index("ix_template_client_id", table_name="template")
    op.drop_table("template")
    op.drop_table("client")
