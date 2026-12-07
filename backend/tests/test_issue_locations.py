"""Goal 5: findings know where they are on the part, and walls are mapped."""

from __future__ import annotations

import pytest

from app.models.enums import ManufacturingProcess as P
from app.services.analysis.dfm.rules import evaluate
from tests.test_dfm_rules import config, geometry

pytest.importorskip("OCP")

from app.services.cad.occt_processor import OcctCadProcessor  # noqa: E402


@pytest.fixture(scope="module")
def engine() -> OcctCadProcessor:
    return OcctCadProcessor()


def at(location) -> tuple[float, float, float]:
    return (location.x, location.y, location.z)


# --- feature locations, measured -----------------------------------------------------
def test_hole_centre_is_on_its_axis_at_mid_depth(engine, cad_files):
    hole = engine.extract_geometry(cad_files["plate_step"], ".step").features.holes[0]
    # The plate's 20 mm hole runs through 20 mm of material at (50, 30).
    assert (hole.center.x, hole.center.y, hole.center.z) == pytest.approx((50.0, 30.0, 10.0), abs=1e-6)
    assert abs(hole.axis.z) == pytest.approx(1.0)


def test_sealed_void_is_located(engine, cad_files):
    voids = engine.extract_geometry(cad_files["hollow_step"], ".step").features.voids
    assert len(voids) == 1
    assert (voids[0].center.x, voids[0].center.y, voids[0].center.z) == pytest.approx((25, 25, 25), abs=1e-6)
    assert voids[0].size_mm == pytest.approx(46.0, abs=1e-4)


def test_thin_spots_are_on_the_thin_wall_and_spread_apart(engine, cad_files):
    wall = engine.extract_geometry(cad_files["hollow_step"], ".step").wall_thickness
    spots = wall.thin_spots
    assert 1 < len(spots) <= 12
    assert all(s.thickness_mm == pytest.approx(2.0, abs=1e-3) for s in spots)
    # 5% of the 50 mm part, so the markers mark distinct places.
    for i, a in enumerate(spots):
        for b in spots[i + 1:]:
            gap = ((a.point.x - b.point.x) ** 2 + (a.point.y - b.point.y) ** 2 + (a.point.z - b.point.z) ** 2) ** 0.5
            assert gap >= 2.5 - 1e-9


# --- findings carry their locations -----------------------------------------------------
def test_small_and_deep_hole_findings_point_at_the_offending_holes():
    holes = [
        {"diameter_mm": 1.0, "depth_mm": 20.0, "through": True, "center": {"x": 5, "y": 6, "z": 7}},
        {"diameter_mm": 10.0, "depth_mm": 20.0, "through": True, "center": {"x": 50, "y": 30, "z": 10}},
    ]
    g = geometry(features={"holes": holes, "smallest_hole_diameter_mm": 1.0, "deepest_hole_ratio": 20.0})
    findings = {f.id: f for f in evaluate(g, config(P.FDM_3D_PRINTING, material="pla"))}

    # Only the 1 mm hole breaks FDM's 2 mm minimum and its 12:1 depth ratio (20:1).
    assert [at(l) for l in findings["small_hole"].locations] == [(5, 6, 7)]
    assert findings["small_hole"].locations[0].size_mm == 1.0
    assert [at(l) for l in findings["deep_hole"].locations] == [(5, 6, 7)]


def test_tight_corner_and_thin_wall_findings_are_located():
    g = geometry(
        wall_thickness={"min_mm": 0.4, "p05_mm": 0.5, "thin_spots": [
            {"point": {"x": 1, "y": 2, "z": 3}, "thickness_mm": 0.4},
            {"point": {"x": 9, "y": 9, "z": 9}, "thickness_mm": 5.0},  # fine: not marked
        ]},
        features={"min_internal_corner_radius_mm": 0.5, "internal_corners": [
            {"radius_mm": 0.5, "point": {"x": 4, "y": 4, "z": 4}},
            {"radius_mm": 3.0, "point": {"x": 8, "y": 8, "z": 8}},
        ]},
    )
    findings = {f.id: f for f in evaluate(g, config())}
    assert [at(l) for l in findings["thin_wall"].locations] == [(1, 2, 3)]
    assert [at(l) for l in findings["tight_internal_corner"].locations] == [(4, 4, 4)]


def test_enclosed_void_is_located_for_every_process():
    g = geometry(topology={"shells": 2},
                 features={"voids": [{"center": {"x": 25, "y": 25, "z": 25}, "size_mm": 46}]})
    for process, material in ((P.CNC_MACHINING, "al_6061_t6"), (P.INJECTION_MOLDING, "abs"),
                              (P.SLS_3D_PRINTING, "nylon_pa12")):
        void = next(f for f in evaluate(g, config(process, material=material, quantity=5000)) if f.id == "enclosed_void")
        assert [at(l) for l in void.locations] == [(25, 25, 25)]


def test_whole_part_findings_have_no_location():
    """A wrong material is not somewhere on the part, and is not drawn as if it were."""
    findings = evaluate(geometry(), config(P.FDM_3D_PRINTING, material="al_6061_t6"))
    mismatch = next(f for f in findings if f.id == "material_process_mismatch")
    assert mismatch.locations == []


def test_reports_saved_before_locations_existed_still_evaluate():
    """Cached geometry from before Goal 5 has holes without centres."""
    g = geometry(features={"holes": [{"diameter_mm": 1.0, "depth_mm": 3.0, "through": True}],
                           "smallest_hole_diameter_mm": 1.0, "deepest_hole_ratio": 3.0})
    small = next(f for f in evaluate(g, config(P.FDM_3D_PRINTING, material="pla")) if f.id == "small_hole")
    assert small.locations == []


# --- thickness map ---------------------------------------------------------------------
def _upload(client, cad_files, key, name):
    return client.post("/api/v1/uploads", files={"file": (name, cad_files[key].read_bytes(), "application/step")}).json()["id"]


def test_thickness_map_matches_the_viewer_mesh_triangle_for_triangle(client, cad_files):
    from app.services.cad.mesh import from_binary_stl

    upload_id = _upload(client, cad_files, "hollow_step", "hollow.step")
    mesh = from_binary_stl(client.get(f"/api/v1/uploads/{upload_id}/mesh").content)
    data = client.get(f"/api/v1/uploads/{upload_id}/thickness").json()

    assert data["triangles"] == len(mesh.triangles) == len(data["thickness_mm"])
    assert all(t == pytest.approx(2.0, abs=1e-3) for t in data["thickness_mm"])
    assert data["min_mm"] == pytest.approx(2.0, abs=1e-3)
    assert "edge of a plate" in data["note"]


def test_thickness_map_is_cached_and_removed_with_the_upload(client, cad_files, monkeypatch):
    from app.api import deps
    from app.services.cad import mesh as meshes

    upload_id = _upload(client, cad_files, "plate_step", "plate.step")
    calls = []
    original = meshes.triangle_thickness
    monkeypatch.setattr("app.services.geometry_service.triangle_thickness",
                        lambda m: calls.append(1) or original(m))

    first = client.get(f"/api/v1/uploads/{upload_id}/thickness").json()
    assert client.get(f"/api/v1/uploads/{upload_id}/thickness").json() == first
    assert len(calls) == 1

    cached = deps.get_storage().path(f"{upload_id}.thickness.json")
    assert cached.is_file()
    client.delete(f"/api/v1/uploads/{upload_id}")
    assert not cached.exists()


def test_too_detailed_a_mesh_is_refused_with_a_reason(client, cad_files, monkeypatch):
    monkeypatch.setattr("app.services.geometry_service.MAX_MAP_TRIANGLES", 5)
    upload_id = _upload(client, cad_files, "plate_step", "plate.step")
    response = client.get(f"/api/v1/uploads/{upload_id}/thickness")
    assert response.status_code == 422
    assert "too detailed" in response.json()["error"]["message"]
