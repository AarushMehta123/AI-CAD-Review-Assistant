"""Analysis job orchestration.

The central assertion in this file: an analysis job reports exactly what it
computed - real measurements where a module exists, an explicit
`not_implemented` where it does not, and a reasoned failure for a bad model.
"""

from __future__ import annotations

import pytest

from tests.cad_fixtures import PLATE_VOLUME


@pytest.fixture
def upload_id(client, step_file) -> str:
    name, content, mime = step_file
    return client.post("/api/v1/uploads", files={"file": (name, content, mime)}).json()["id"]


def _payload(upload_id: str, modules=None) -> dict:
    return {
        "upload_id": upload_id,
        "name": "Bracket review",
        "config": {
            "material_id": "al_6061_t6",
            "process": "cnc_machining",
            "quantity": 100,
            "modules": modules or ["geometry", "cost"],
        },
    }


def test_every_requested_module_produces_a_result(client, upload_id):
    response = client.post("/api/v1/analyses", json=_payload(upload_id))

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Bracket review"
    assert body["status"] == "completed"
    tasks = {t["module"]: t for t in body["tasks"]}

    geometry = tasks["geometry"]
    assert geometry["status"] == "completed"
    assert geometry["result"]["mass"]["volume_mm3"] == pytest.approx(PLATE_VOLUME, rel=1e-9)
    assert geometry["result"]["topology"]["through_holes"] == 1
    assert tasks["cost"]["status"] == "completed"
    assert tasks["cost"]["result"]["unit_cost"] > 0
    assert body["upload"]["filename"] == "bracket.step"


def test_without_a_cad_kernel_the_job_is_blocked_and_says_why(client, upload_id):
    """The not-implemented path is still real: a server missing the kernel."""
    from app.api import deps
    from app.main import app
    from app.services.analysis_service import AnalysisService
    from app.services.cad.base import UnimplementedCadProcessor
    from app.services.geometry_service import GeometryService

    app.dependency_overrides[deps.get_analysis_service] = lambda: AnalysisService(
        deps.get_repository(),
        GeometryService(deps.get_repository(), deps.get_storage(), UnimplementedCadProcessor()),
    )
    try:
        body = client.post("/api/v1/analyses", json=_payload(upload_id, ["geometry"])).json()
    finally:
        app.dependency_overrides.clear()

    assert body["status"] == "blocked"
    task = body["tasks"][0]
    assert task["status"] == "not_implemented"
    assert task["result"] is None
    assert "cadquery-ocp" in task["message"]


def test_removed_structural_module_is_rejected(client, upload_id):
    response = client.post("/api/v1/analyses", json=_payload(upload_id, ["structural"]))
    assert response.status_code == 422


def test_saved_analyses_naming_the_removed_module_still_load():
    from app.models.domain import AnalysisJob

    saved = {
        "upload_id": "upl_x", "name": "Old job",
        "config": {"material_id": "al_6061_t6", "process": "cnc_machining", "quantity": 1,
                   "modules": ["geometry", "structural"]},
        "tasks": [{"module": "geometry", "status": "completed"},
                  {"module": "structural", "status": "not_implemented", "message": "Scheduled for Goal 5"}],
    }
    job = AnalysisJob.model_validate(saved)
    assert [m.value for m in job.config.modules] == ["geometry"]
    assert [t.module.value for t in job.tasks] == ["geometry"]


def test_unreadable_model_fails_the_geometry_task_with_a_reason(client, geometryless_step_file):
    name, content, mime = geometryless_step_file
    bad_id = client.post("/api/v1/uploads", files={"file": (name, content, mime)}).json()["id"]

    body = client.post("/api/v1/analyses", json=_payload(bad_id, ["geometry", "cost"])).json()
    tasks = {t["module"]: t for t in body["tasks"]}

    assert body["status"] == "failed"
    assert tasks["geometry"]["status"] == "failed"
    assert tasks["geometry"]["result"] is None
    assert "no transferable geometry" in tasks["geometry"]["message"]
    # A module that depends on geometry fails with it, and says why.
    assert tasks["cost"]["status"] == "failed"
    assert tasks["cost"]["result"] is None


def test_geometry_is_computed_once_per_upload(client, upload_id, monkeypatch):
    from app.services.cad.occt_processor import OcctCadProcessor

    calls = []
    original = OcctCadProcessor.extract_geometry

    def counting(self, *args, **kwargs):
        calls.append(1)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(OcctCadProcessor, "extract_geometry", counting)
    for _ in range(3):
        client.post("/api/v1/analyses", json=_payload(upload_id, ["geometry"]))
    assert len(calls) == 1


def test_job_is_retrievable_and_listed(client, upload_id):
    job_id = client.post("/api/v1/analyses", json=_payload(upload_id)).json()["id"]

    assert client.get(f"/api/v1/analyses/{job_id}").json()["id"] == job_id
    assert job_id in [j["id"] for j in client.get("/api/v1/analyses").json()]


def test_rejects_unknown_upload(client):
    response = client.post("/api/v1/analyses", json=_payload("upl_missing"))
    assert response.status_code == 404


def test_rejects_unknown_material(client, upload_id):
    payload = _payload(upload_id)
    payload["config"]["material_id"] = "unobtanium"
    assert client.post("/api/v1/analyses", json=payload).status_code == 422


def test_rejects_empty_module_selection(client, upload_id):
    payload = _payload(upload_id)
    payload["config"]["modules"] = []
    assert client.post("/api/v1/analyses", json=payload).status_code == 422


def test_rejects_invalid_quantity(client, upload_id):
    payload = _payload(upload_id)
    payload["config"]["quantity"] = 0
    assert client.post("/api/v1/analyses", json=payload).status_code == 422


def test_custom_material_is_accepted(client, upload_id):
    payload = _payload(upload_id)
    payload["config"]["material_id"] = "custom"
    assert client.post("/api/v1/analyses", json=payload).status_code == 201
