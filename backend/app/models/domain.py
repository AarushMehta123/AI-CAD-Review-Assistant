"""Core domain entities.

These are plain Pydantic models rather than ORM rows on purpose. The repository
layer (`app.repositories`) persists them, so moving from the JSON store to
PostgreSQL later means writing one new repository -- not touching services or
routes.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, Field, field_validator

from app.models.enums import (
    AnalysisModule,
    JobStatus,
    RETIRED_MODULES,
    ManufacturingProcess,
    SurfaceFinish,
    TaskStatus,
    ToleranceClass,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class User(BaseModel):
    """An account. Every upload and analysis belongs to exactly one."""

    id: str = Field(default_factory=lambda: _new_id("usr"))
    email: str
    name: str
    # scrypt digest with its parameters and salt; never the password itself.
    password_hash: str
    created_at: datetime = Field(default_factory=_now)


class Session(BaseModel):
    """A signed-in browser. Only a hash of the session token is stored."""

    token_hash: str
    user_id: str
    created_at: datetime = Field(default_factory=_now)
    expires_at: datetime


class Upload(BaseModel):
    """A CAD file that has been received and validated, but not yet parsed."""

    id: str = Field(default_factory=lambda: _new_id("upl"))
    # The account that uploaded it. None only for records made before
    # accounts existed; the first account to sign up adopts those.
    owner_id: str | None = None
    filename: str
    extension: str
    format_label: str
    size_bytes: int
    content_hash: str
    storage_key: str
    created_at: datetime = Field(default_factory=_now)

    # Populated by the OCCT pipeline in Goal 2. Null until then -- never guessed.
    geometry_summary: dict | None = None


class AnalysisConfig(BaseModel):
    """User-supplied inputs that future analysis modules will consume."""

    material_id: str
    process: ManufacturingProcess
    quantity: int = Field(ge=1, le=1_000_000)
    modules: list[AnalysisModule]
    notes: str | None = None
    # Cost inputs. Defaults reproduce a bare manufacturing cost.
    tolerance: ToleranceClass = ToleranceClass.STANDARD
    finish: SurfaceFinish = SurfaceFinish.AS_MADE
    margin_percent: float = Field(default=0.0, ge=0, le=200)

    @field_validator("modules", mode="before")
    @classmethod
    def _drop_retired(cls, value):
        return [m for m in value if str(m) not in RETIRED_MODULES] if isinstance(value, list) else value


class AnalysisTask(BaseModel):
    """One module's slice of an analysis job."""

    module: AnalysisModule
    status: TaskStatus = TaskStatus.PENDING
    message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    # Filled by the analyzer once implemented. Absent means "no result", which
    # the UI renders as such rather than inventing numbers.
    result: dict | None = None


class AnalysisJob(BaseModel):
    id: str = Field(default_factory=lambda: _new_id("job"))
    owner_id: str | None = None
    upload_id: str
    name: str
    config: AnalysisConfig
    status: JobStatus = JobStatus.QUEUED
    tasks: list[AnalysisTask] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)

    @field_validator("tasks", mode="before")
    @classmethod
    def _drop_retired_tasks(cls, value):
        if not isinstance(value, list):
            return value
        return [
            t for t in value
            if str(t.get("module") if isinstance(t, dict) else getattr(t, "module", "")) not in RETIRED_MODULES
        ]

    def task(self, module: AnalysisModule) -> AnalysisTask | None:
        return next((t for t in self.tasks if t.module == module), None)
