"""GET /uploads/{id}/mesh: display triangles for the 3D viewer."""

from __future__ import annotations

import numpy as np
import pytest

from app.services.cad.mesh import TriangleMesh, signed_volume
from tests import cad_fixtures as ref


def _upload(client, name: str, content: bytes) -> str:
    response = client.post("/api/v1/uploads", files={"file": (name, content, "application/octet-stream")})
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def _parse_binary_stl(data: bytes) -> TriangleMesh:
    count = int(np.frombuffer(data, dtype="<u4", count=1, offset=80)[0])
    assert len(data) == 84 + 50 * count, "binary STL size must match its triangle count"
    record = np.dtype([("n", "<f4", (3,)), ("v", "<f4", (9,)), ("a", "<u2")])
    tris = np.frombuffer(data, dtype=record, count=count, offset=84)["v"].reshape(-1, 3).astype(float)
    return TriangleMesh(tris, np.arange(len(tris)).reshape(-1, 3))


@pytest.mark.parametrize(
    "key, name",
    [("plate_step", "p.step"), ("plate_iges", "p.igs"), ("fcstd_partdesign", "p.FCStd")],
)
def test_brep_mesh_matches_the_part(client, cad_files, key, name):
    upload_id = _upload(client, name, cad_files[key].read_bytes())

    response = client.get(f"/api/v1/uploads/{upload_id}/mesh")

    assert response.status_code == 200
    assert response.headers["content-type"] == "model/stl"
    mesh = _parse_binary_stl(response.content)
    size = np.ptp(mesh.vertices, axis=0)
    assert size == pytest.approx(ref.PLATE_SIZE, abs=0.05)
    # Outward winding: faces would render inside-out otherwise. Tessellation
    # approximates the bore, so volume is close rather than exact.
    assert signed_volume(mesh) == pytest.approx(ref.PLATE_VOLUME, rel=0.01)


def test_stl_upload_mesh(client, cad_files):
    upload_id = _upload(client, "box.stl", cad_files["box_stl"].read_bytes())
    mesh = _parse_binary_stl(client.get(f"/api/v1/uploads/{upload_id}/mesh").content)
    assert abs(signed_volume(mesh)) == pytest.approx(ref.BOX_VOLUME, rel=1e-6)


def test_mesh_is_cached_and_removed_with_the_upload(client, cad_files, monkeypatch):
    from app.api import deps
    from app.services.cad.occt_processor import OcctCadProcessor

    upload_id = _upload(client, "p.step", cad_files["plate_step"].read_bytes())
    calls = []
    original = OcctCadProcessor.view_mesh
    monkeypatch.setattr(OcctCadProcessor, "view_mesh",
                        lambda self, *a: calls.append(1) or original(self, *a))

    first = client.get(f"/api/v1/uploads/{upload_id}/mesh").content
    second = client.get(f"/api/v1/uploads/{upload_id}/mesh").content
    assert first == second and len(calls) == 1

    cached = deps.get_storage().path(f"{upload_id}.view.stl")
    assert cached.is_file()
    assert client.delete(f"/api/v1/uploads/{upload_id}").status_code == 204
    assert not cached.exists()


def test_unreadable_model_has_no_mesh(client, geometryless_step_file):
    name, content, _ = geometryless_step_file
    upload_id = _upload(client, name, content)
    response = client.get(f"/api/v1/uploads/{upload_id}/mesh")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "cad_processing_failed"
