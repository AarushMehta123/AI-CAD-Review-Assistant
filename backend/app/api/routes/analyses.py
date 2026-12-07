"""Analysis job endpoints."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import (
    get_analysis_service,
    get_current_user,
    get_geometry_service,
    get_upload_service,
)
from app.models.domain import AnalysisConfig, AnalysisJob, User
from app.schemas.api import (
    AnalysisConfigRequest,
    AnalysisResponse,
    CreateAnalysisRequest,
    TaskResponse,
    UploadResponse,
)
from app.services.analysis.registry import get_analyzer
from app.services.analysis_service import AnalysisService
from app.services.geometry_service import GeometryService
from app.services.reports.pdf import PdfReportGenerator, mesh_from_binary_stl
from app.services.upload_service import UploadService

router = APIRouter(prefix="/analyses", tags=["analyses"])


def _to_response(job: AnalysisJob, upload: UploadResponse | None) -> AnalysisResponse:
    tasks = []
    for task in job.tasks:
        analyzer = get_analyzer(task.module)
        tasks.append(
            TaskResponse(
                module=task.module,
                label=analyzer.info.label if analyzer else task.module,
                status=task.status,
                message=task.message,
                started_at=task.started_at,
                finished_at=task.finished_at,
                result=task.result,
            )
        )
    return AnalysisResponse(
        id=job.id,
        upload_id=job.upload_id,
        name=job.name,
        status=job.status,
        config=AnalysisConfigRequest(**job.config.model_dump()),
        tasks=tasks,
        created_at=job.created_at,
        updated_at=job.updated_at,
        upload=upload,
    )


def _upload_response(
    upload_id: str, uploads: UploadService, owner_id: str
) -> UploadResponse | None:
    """Attach upload details, tolerating an upload the user has since removed."""
    try:
        record = uploads.get(upload_id, owner_id=owner_id)
    except Exception:  # noqa: BLE001 - absence is not an error for this view
        return None
    return UploadResponse(**record.model_dump(exclude={"storage_key"}))


@router.post("", response_model=AnalysisResponse, status_code=status.HTTP_201_CREATED)
def create_analysis(
    payload: CreateAnalysisRequest,
    service: AnalysisService = Depends(get_analysis_service),
    uploads: UploadService = Depends(get_upload_service),
    user: User = Depends(get_current_user),
) -> AnalysisResponse:
    """Create and run an analysis job.

    Tasks are dispatched through the analyzer registry. Modules that are not
    built yet return `not_implemented` with the goal that delivers them --
    no placeholder numbers are produced.
    """
    job = service.create_job(
        payload.upload_id,
        payload.name,
        AnalysisConfig(**payload.config.model_dump()),
        owner_id=user.id,
    )
    return _to_response(job, _upload_response(job.upload_id, uploads, user.id))


@router.get("", response_model=list[AnalysisResponse])
def list_analyses(
    limit: int = 50,
    service: AnalysisService = Depends(get_analysis_service),
    uploads: UploadService = Depends(get_upload_service),
    user: User = Depends(get_current_user),
) -> list[AnalysisResponse]:
    return [
        _to_response(job, _upload_response(job.upload_id, uploads, user.id))
        for job in service.list_jobs(limit, owner_id=user.id)
    ]


@router.get("/{job_id}", response_model=AnalysisResponse)
def get_analysis(
    job_id: str,
    service: AnalysisService = Depends(get_analysis_service),
    uploads: UploadService = Depends(get_upload_service),
    user: User = Depends(get_current_user),
) -> AnalysisResponse:
    job = service.get_job(job_id, owner_id=user.id)
    return _to_response(job, _upload_response(job.upload_id, uploads, user.id))


@router.get(
    "/{job_id}/report",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}, "description": "The report as PDF."}},
)
def get_analysis_report(
    job_id: str,
    service: AnalysisService = Depends(get_analysis_service),
    uploads: UploadService = Depends(get_upload_service),
    geometry: GeometryService = Depends(get_geometry_service),
    user: User = Depends(get_current_user),
) -> Response:
    """Download the engineering report for an analysis as PDF.

    Built from the stored results, not by re-running the analysis, so it
    matches what the app showed. Orthographic views are included when the
    model file is still available.
    """
    job = service.get_job(job_id, owner_id=user.id)
    try:
        upload = uploads.get(job.upload_id, owner_id=user.id)
    except Exception:  # noqa: BLE001 - a removed model still has a report
        upload = None

    mesh = None
    if upload is not None:
        try:
            mesh = mesh_from_binary_stl(geometry.view_mesh_path(upload).read_bytes())
        except Exception:  # noqa: BLE001 - drawings are optional; the report is not
            mesh = None

    pdf = PdfReportGenerator().generate(job, upload, mesh)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{_report_filename(job)}"'},
    )


def _report_filename(job: AnalysisJob) -> str:
    """A filename that is safe in a header and on any filesystem."""
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", job.name).strip("-._")[:60] or job.id
    return f"{stem}-report.pdf"
