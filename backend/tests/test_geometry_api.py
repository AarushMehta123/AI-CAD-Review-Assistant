"""GET /uploads/{id}/geometry."""

from __future__ import annotations

import pytest

from tests.cad_fixtures import PLATE_VOLUME


def _upload(client, file) -> str:
    name, content, mime = file
    return client.post("/api/v1/uploads", files={"file": (name, content, mime)}).json()["id"]


def test_returns_measured_geometry_and_caches_it(client, step_file):
    upload_id = _upload(client, step_file)
    assert client.get(f"/api/v1/uploads/{upload_id}").json()["geometry_summary"] is None

    response = client.get(f"/api/v1/uploads/{upload_id}/geometry")

    assert response.status_code == 200
    body = response.json()
    assert body["mass"]["volume_mm3"] == pytest.approx(PLATE_VOLUME, rel=1e-9)
    assert body["units"] == "mm"
    assert body["engine"]["kernel"] == "Open CASCADE Technology"
    cached = client.get(f"/api/v1/uploads/{upload_id}").json()["geometry_summary"]
    assert cached["mass"]["volume_mm3"] == body["mass"]["volume_mm3"]


def test_unreadable_model_is_422_with_reason(client, geometryless_step_file):
    upload_id = _upload(client, geometryless_step_file)
    response = client.get(f"/api/v1/uploads/{upload_id}/geometry")

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "cad_processing_failed"
    assert "no transferable geometry" in error["message"]


def test_missing_kernel_is_501_not_a_crash(client, step_file):
    from app.api import deps
    from app.main import app
    from app.services.cad.base import UnimplementedCadProcessor
    from app.services.geometry_service import GeometryService

    upload_id = _upload(client, step_file)
    app.dependency_overrides[deps.get_geometry_service] = lambda: GeometryService(
        deps.get_repository(), deps.get_storage(), UnimplementedCadProcessor()
    )
    try:
        response = client.get(f"/api/v1/uploads/{upload_id}/geometry")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 501
    assert response.json()["error"]["code"] == "not_implemented"


def test_unknown_upload_is_404(client):
    assert client.get("/api/v1/uploads/upl_missing/geometry").status_code == 404
