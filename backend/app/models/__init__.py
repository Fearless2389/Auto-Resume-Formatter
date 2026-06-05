"""ORM models. Import each module here so Alembic + StartupRecovery see them."""

from __future__ import annotations

from app.models.batch_job import BatchJob  # noqa: F401
from app.models.client import Client  # noqa: F401
from app.models.employee import Employee  # noqa: F401
from app.models.generated_resume import GeneratedResume  # noqa: F401
from app.models.template import Template  # noqa: F401

__all__ = ["BatchJob", "Client", "Employee", "GeneratedResume", "Template"]
