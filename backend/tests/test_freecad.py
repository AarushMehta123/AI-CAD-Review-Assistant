"""FreeCAD project support: measure the finished part, never the history."""

from __future__ import annotations

import pytest

from app.core.errors import CadProcessingError
from tests import cad_fixtures as ref

pytest.importorskip("OCP")

from app.services.cad.occt_processor import OcctCadProcessor  # noqa: E402

EXACT = 1e-9


@pytest.fixture(scope="module")
def engine() -> OcctCadProcessor:
    return OcctCadProcessor()


def test_partdesign_body_is_measured_once_not_per_feature(engine, cad_files):
    """Pad and Pocket shapes are cumulative; summing them would overcount."""
    r = engine.extract_geometry(cad_files["fcstd_partdesign"], ".fcstd")

    assert r.source_format == "fcstd"
    assert r.mass.volume_mm3 == pytest.approx(ref.PLATE_VOLUME, rel=EXACT)
    assert r.topology.through_holes == 1
    assert r.source_note == "Measured FreeCAD body 'Bracket' (final feature: Pocket)."
    assert "millimetres" in r.unit_note
    assert r.integrity.warnings == []


def test_part_workbench_boolean_inputs_are_not_measured(engine, cad_files):
    r = engine.extract_geometry(cad_files["fcstd_part_cut"], ".fcstd")

    assert r.mass.volume_mm3 == pytest.approx(ref.PLATE_VOLUME, rel=EXACT)
    assert "'Plate'" in r.source_note
    assert "Box" not in r.source_note


def test_separate_bodies_are_measured_together_with_a_warning(engine, cad_files):
    r = engine.extract_geometry(cad_files["fcstd_two_bodies"], ".fcstd")

    assert r.mass.volume_mm3 == pytest.approx(ref.TWO_BODY_VOLUME, rel=EXACT)
    assert r.topology.solids == 2
    assert any("2 separate parts" in w and "'Block'" in w and "'Shell'" in w
               for w in r.integrity.warnings)


def test_project_without_solids_is_explained(engine, cad_files):
    with pytest.raises(CadProcessingError, match="no solid part"):
        engine.extract_geometry(cad_files["fcstd_sketch_only"], ".fcstd")


# --- through the API ----------------------------------------------------------------
def test_fcstd_upload_and_analysis(client, cad_files):
    content = cad_files["fcstd_partdesign"].read_bytes()
    upload = client.post("/api/v1/uploads", files={"file": ("bracket.FCStd", content, "application/zip")})

    assert upload.status_code == 201
    assert upload.json()["format_label"] == "FreeCAD"

    geometry = client.get(f"/api/v1/uploads/{upload.json()['id']}/geometry").json()
    assert geometry["mass"]["volume_mm3"] == pytest.approx(ref.PLATE_VOLUME, rel=EXACT)


def test_capabilities_list_freecad(client):
    formats = {f["label"]: f for f in client.get("/api/v1/capabilities").json()["formats"]}
    assert formats["FreeCAD"]["extensions"] == [".fcstd"]
    assert formats["FreeCAD"]["parsing_implemented"] is True


def test_non_freecad_zip_named_fcstd_is_rejected(client):
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("notes.txt", "hello")
    response = client.post("/api/v1/uploads", files={"file": ("x.FCStd", buffer.getvalue(), "application/zip")})

    assert response.status_code == 422
    assert "not a FreeCAD project" in response.json()["error"]["message"]


def test_freecad_project_named_step_suggests_renaming(client, cad_files):
    content = cad_files["fcstd_partdesign"].read_bytes()
    response = client.post("/api/v1/uploads", files={"file": ("postit.step", content, "application/step")})

    assert response.status_code == 422
    assert ".FCStd" in response.json()["error"]["detail"]
