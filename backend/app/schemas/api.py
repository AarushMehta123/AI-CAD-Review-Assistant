"""API request/response schemas.

Kept separate from `app.models.domain` so the wire format can evolve
independently of internal storage.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import (
    AnalysisModule,
    JobStatus,
    ManufacturingProcess,
    SurfaceFinish,
    TaskStatus,
    ToleranceClass,
)


# --- health / capabilities -------------------------------------------------
class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str
    version: str


class FormatInfo(BaseModel):
    key: str
    label: str
    extensions: list[str]
    kind: str
    parsing_implemented: bool
    note: str


class MaterialInfo(BaseModel):
    id: str
    name: str
    category: str
    density_kg_m3: float
    yield_strength_mpa: float
    elastic_modulus_gpa: float
    note: str


class ProcessInfo(BaseModel):
    id: ManufacturingProcess
    label: str


class ModuleInfo(BaseModel):
    module: AnalysisModule
    label: str
    description: str
    implemented: bool
    planned_in: str
    depends_on: list[AnalysisModule]


class AiInfo(BaseModel):
    """What AI interpretation this deployment can offer a visitor."""

    provider: str
    enabled: bool = Field(description="True when some agent can run without the visitor doing anything.")
    accepts_visitor_key: bool = Field(description="Whether a visitor may supply their own key.")
    per_hour_per_visitor: int | None = None
    shared_remaining_today: int | None = None
    note: str


class CapabilitiesResponse(BaseModel):
    """Everything the UI needs to render truthfully.

    The frontend renders "Available" vs "Planned" from these flags rather than
    from hardcoded copy, so the UI cannot claim a capability the backend lacks.
    """

    formats: list[FormatInfo]
    materials: list[MaterialInfo]
    processes: list[ProcessInfo]
    modules: list[ModuleInfo]
    ai: AiInfo
    max_upload_bytes: int


# --- uploads ---------------------------------------------------------------
class UploadResponse(BaseModel):
    id: str
    filename: str
    extension: str
    format_label: str
    size_bytes: int
    content_hash: str
    created_at: datetime
    geometry_summary: dict | None = None


# --- analyses --------------------------------------------------------------
class AnalysisConfigRequest(BaseModel):
    material_id: str = Field(min_length=1)
    process: ManufacturingProcess
    quantity: int = Field(ge=1, le=1_000_000)
    modules: list[AnalysisModule] = Field(min_length=1)
    notes: str | None = Field(default=None, max_length=2000)
    tolerance: ToleranceClass = ToleranceClass.STANDARD
    finish: SurfaceFinish = SurfaceFinish.AS_MADE
    margin_percent: float = Field(default=0.0, ge=0, le=200)


class CreateAnalysisRequest(BaseModel):
    upload_id: str = Field(min_length=1)
    name: str | None = Field(default=None, max_length=200)
    config: AnalysisConfigRequest


class TaskResponse(BaseModel):
    module: AnalysisModule
    label: str
    status: TaskStatus
    message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: dict | None = None


class AnalysisResponse(BaseModel):
    id: str
    upload_id: str
    name: str
    status: JobStatus
    config: AnalysisConfigRequest
    tasks: list[TaskResponse]
    created_at: datetime
    updated_at: datetime
    upload: UploadResponse | None = None
