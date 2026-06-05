"""employee table.

Revision ID: 0001_employee
Revises:
Create Date: 2026-06-05
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0001_employee"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "employee",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, server_default=""),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(64), nullable=True),
        sa.Column("location", sa.String(255), nullable=True),
        sa.Column("raw_file_path", sa.String(512), nullable=False),
        sa.Column("raw_file_format", sa.String(8), nullable=False),
        sa.Column("raw_file_hash", sa.String(64), nullable=True),
        sa.Column("raw_text_length", sa.Integer(), nullable=True),
        sa.Column("parsed_data", JSONB(), nullable=True),
        sa.Column("parse_status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("parse_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("raw_file_hash", name="uq_employee_raw_file_hash"),
    )
    op.create_index("ix_employee_raw_file_hash", "employee", ["raw_file_hash"])
    op.create_index("ix_employee_parse_status", "employee", ["parse_status"])


def downgrade() -> None:
    op.drop_index("ix_employee_parse_status", table_name="employee")
    op.drop_index("ix_employee_raw_file_hash", table_name="employee")
    op.drop_table("employee")
