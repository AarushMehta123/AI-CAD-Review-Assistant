"""CAD file upload endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.deps import get_current_user, get_geometry_service, get_upload_service
from app.models.domain import Upload, User
from app.schemas.api import UploadResponse
from app.services.cad.geometry import GeometryReport
from app.services.geometry_service import GeometryService
from app.services.upload_service import UploadService

router = APIRouter(prefix="/uploads", tags=["uploads"])


def _to_response(upload: Upload) -> UploadResponse:
    return UploadResponse(**upload.model_dump(exclude={"storage_key"}))


@router.post("", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
def create_upload(
    file: UploadFile = File(...),
    service: UploadService = Depends(get_upload_service),
    user: User = Depends(get_current_user),
) -> UploadResponse:
    """Validate and store a CAD file.

    The file is stored as working data only and nothing is sent to any
    external service. Geometry is not extracted here, which keeps uploads
    fast; it is computed on first use (see `GET /uploads/{id}/geometry`).
    """
    return _to_response(service.create_upload(file.filename, file.file, owner_id=user.id))


class CompletePartsRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    parts: int = Field(ge=1)


@router.put("/parts/{session_id}/{index}", status_code=status.HTTP_204_NO_CONTENT)
async def upload_part(
    session_id: str,
    index: int,
    request: Request,
    service: UploadService = Depends(get_upload_service),
    user: User = Depends(get_current_user),
) -> None:
    """Store one part of a file too large for a single request.

    Hosts limit a request body (Vercel: 4.5 MB), so the browser splits larger
    files into numbered parts of up to 4 MB, sent as the raw request body, then
    calls `POST /uploads/parts/{session_id}/complete`.
    """
    content = await request.body()
    await run_in_threadpool(service.save_part, user.id, session_id, index, content)


@router.post(
    "/parts/{session_id}/complete",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
)
def complete_parts(
    session_id: str,
    body: CompletePartsRequest,
    service: UploadService = Depends(get_upload_service),
    user: User = Depends(get_current_user),
) -> UploadResponse:
    """Join the parts into one upload, validated exactly like a direct upload."""
    return _to_response(
        service.complete_parts(user.id, session_id, body.filename, body.parts)
    )


@router.get("", response_model=list[UploadResponse])
def list_uploads(
    limit: int = 50,
    service: UploadService = Depends(get_upload_service),
    user: User = Depends(get_current_user),
) -> list[UploadResponse]:
    return [_to_response(u) for u in service.list(limit, owner_id=user.id)]


@router.get("/{upload_id}", response_model=UploadResponse)
def get_upload(
    upload_id: str,
    service: UploadService = Depends(get_upload_service),
    user: User = Depends(get_current_user),
) -> UploadResponse:
    return _to_response(service.get(upload_id, owner_id=user.id))


@router.get("/{upload_id}/geometry", response_model=GeometryReport)
def get_upload_geometry(
    upload_id: str,
    uploads: UploadService = Depends(get_upload_service),
    geometry: GeometryService = Depends(get_geometry_service),
    user: User = Depends(get_current_user),
) -> dict:
    """Measure the model with the OCCT engine (cached after the first call).

    422 `cad_processing_failed` if the file cannot be measured;
    501 `not_implemented` if the CAD kernel is not installed on this server.
    """
    return geometry.get_or_compute(uploads.get(upload_id, owner_id=user.id))


@router.get("/{upload_id}/mesh", response_class=FileResponse)
def get_upload_mesh(
    upload_id: str,
    uploads: UploadService = Depends(get_upload_service),
    geometry: GeometryService = Depends(get_geometry_service),
    user: User = Depends(get_current_user),
) -> FileResponse:
    """The model as binary STL for the 3D viewer (Z-up, millimetres).

    Display geometry only: measurements come from `/geometry`, which integrates
    the exact B-Rep rather than these triangles.
    """
    path = geometry.view_mesh_path(uploads.get(upload_id, owner_id=user.id))
    return FileResponse(
        path, media_type="model/stl", headers={"Cache-Control": "private, max-age=3600"}
    )


@router.get("/{upload_id}/thickness")
def get_upload_thickness(
    upload_id: str,
    uploads: UploadService = Depends(get_upload_service),
    geometry: GeometryService = Depends(get_geometry_service),
    user: User = Depends(get_current_user),
) -> dict:
    """Wall thickness per triangle of `/mesh`, for colouring the 3D viewer.

    Value `i` belongs to triangle `i` of the mesh file. `null` where no
    opposite wall was found.
    """
    return geometry.thickness_map(uploads.get(upload_id, owner_id=user.id))


@router.delete("/{upload_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_upload(
    upload_id: str,
    service: UploadService = Depends(get_upload_service),
    user: User = Depends(get_current_user),
) -> None:
    """Discard an upload and its stored file."""
    service.delete(upload_id, owner_id=user.id)
