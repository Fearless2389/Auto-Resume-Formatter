"""batch_job + generated_resume tables.

Revision ID: 0003_batch_generated
Revises: 0002_client_template
Create Date: 2026-06-05
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID

revision = "0003_batch_generated"
down_revision = "0002_client_template"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "batch_job",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "template_id",
            UUID(as_uuid=True),
            sa.ForeignKey("template.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("employee_ids", ARRAY(UUID(as_uuid=True)), nullable=False),
        sa.Column("client_request_id", sa.String(128), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="queued"),
        sa.Column("total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_zip_path", sa.String(512), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("generate_pdf", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("client_request_id", name="uq_batch_client_request_id"),
    )
    op.create_index("ix_batch_client_request_id", "batch_job", ["client_request_id"])
    op.create_index("ix_batch_status", "batch_job", ["status"])

    op.create_table(
        "generated_resume",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "batch_job_id",
            UUID(as_uuid=True),
            sa.ForeignKey("batch_job.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "employee_id",
            UUID(as_uuid=True),
            sa.ForeignKey("employee.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "template_id",
            UUID(as_uuid=True),
            sa.ForeignKey("template.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("docx_path", sa.String(512), nullable=True),
        sa.Column("pdf_path", sa.String(512), nullable=True),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("hallucination_report", JSONB(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("regeneration_note", sa.Text(), nullable=True),
        sa.Column(
            "regenerated_from_id",
            UUID(as_uuid=True),
            sa.ForeignKey("generated_resume.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_gen_batch_id", "generated_resume", ["batch_job_id"])
    op.create_index("ix_gen_employee_id", "generated_resume", ["employee_id"])
    op.create_index("ix_gen_template_id", "generated_resume", ["template_id"])
    op.create_index("ix_gen_status", "generated_resume", ["status"])
    op.create_index("ix_gen_expires_at", "generated_resume", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_gen_expires_at", table_name="generated_resume")
    op.drop_index("ix_gen_status", table_name="generated_resume")
    op.drop_index("ix_gen_template_id", table_name="generated_resume")
    op.drop_index("ix_gen_employee_id", table_name="generated_resume")
    op.drop_index("ix_gen_batch_id", table_name="generated_resume")
    op.drop_table("generated_resume")
    op.drop_index("ix_batch_status", table_name="batch_job")
    op.drop_index("ix_batch_client_request_id", table_name="batch_job")
    op.drop_table("batch_job")
