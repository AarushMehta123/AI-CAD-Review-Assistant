"""Accuracy of the OCCT geometry engine against closed-form answers.

Every expected value is computed by hand in `cad_fixtures`, never by the
engine. Exact B-Rep integrals are held to near machine precision; sampled
quantities to what sampling can promise.
"""

from __future__ import annotations

import math

import pytest

from app.core.errors import CadProcessingError
from tests import cad_fixtures as ref

pytest.importorskip("OCP")

from app.services.cad.occt_processor import OcctCadProcessor  # noqa: E402

EXACT = 1e-9  # relative tolerance for B-Rep integrals


@pytest.fixture(scope="module")
def engine() -> OcctCadProcessor:
    return OcctCadProcessor()


@pytest.mark.parametrize("key, ext", [("plate_step", ".step"), ("plate_iges", ".igs")])
def test_brep_mass_properties_are_exact(engine, cad_files, key, ext):
    r = engine.extract_geometry(cad_files[key], ext)

    assert r.representation == "brep"
    assert r.mass.volume_mm3 == pytest.approx(ref.PLATE_VOLUME, rel=EXACT)
    assert r.mass.surface_area_mm2 == pytest.approx(ref.PLATE_AREA, rel=EXACT)
    c = r.mass.centroid  # symmetric part: centroid at the geometric centre
    assert (c.x, c.y, c.z) == pytest.approx((50.0, 30.0, 10.0), abs=1e-6)
    assert r.integrity.closed and r.integrity.valid_brep


@pytest.mark.parametrize("key, ext", [("plate_step", ".step"), ("plate_iges", ".igs")])
def test_brep_dimensions_and_topology(engine, cad_files, key, ext):
    r = engine.extract_geometry(cad_files[key], ext)

    s = r.bounding_box.size
    assert (s.x, s.y, s.z) == pytest.approx(ref.PLATE_SIZE, abs=1e-6)
    assert r.oriented_box.sizes_mm == pytest.approx([100.0, 60.0, 20.0], abs=1e-3)
    assert r.mass.bounding_box_fill_ratio == pytest.approx(ref.PLATE_VOLUME / 120_000, rel=1e-6)
    assert r.topology.faces == 7
    assert r.topology.through_holes == 1
    assert r.topology.surface_types == {"plane": 6, "cylinder": 1}


def test_step_length_units_are_converted_to_mm(engine, cad_files):
    """A cube declared in inches must come back as 25.4 mm, not 1 mm."""
    r = engine.extract_geometry(cad_files["inch_step"], ".step")
    assert r.bounding_box.size.x == pytest.approx(25.4, rel=EXACT)
    assert r.mass.volume_mm3 == pytest.approx(ref.INCH_CUBE_VOLUME_MM3, rel=EXACT)


def test_sealed_void_is_not_a_through_hole(engine, cad_files):
    r = engine.extract_geometry(cad_files["hollow_step"], ".step")
    assert r.mass.volume_mm3 == pytest.approx(ref.HOLLOW_VOLUME, rel=EXACT)
    assert r.topology.shells == 2  # outer skin + internal cavity
    assert r.topology.through_holes == 0


def test_wall_thickness_finds_the_true_wall(engine, cad_files):
    w = engine.extract_geometry(cad_files["hollow_step"], ".step").wall_thickness
    assert w.samples_resolved == w.samples_requested
    assert w.min_mm == pytest.approx(ref.HOLLOW_WALL, abs=1e-3)
    assert w.median_mm == pytest.approx(ref.HOLLOW_WALL, abs=1e-3)
    assert "Sampled at" in w.note


def test_wall_thickness_is_repeatable(engine, cad_files):
    a = engine.extract_geometry(cad_files["plate_step"], ".step").wall_thickness
    b = engine.extract_geometry(cad_files["plate_step"], ".step").wall_thickness
    assert a.model_dump() == b.model_dump()


def test_uniform_part_reports_single_thickness_bin(engine, cad_files):
    """Regression: identical samples once crashed histogram binning."""
    w = engine.extract_geometry(cad_files["inch_step"], ".step").wall_thickness
    assert w.min_mm == pytest.approx(25.4, rel=1e-6)
    assert w.max_mm == pytest.approx(25.4, rel=1e-6)
    assert len(w.histogram) == 1


def test_stl_mesh_measurements(engine, cad_files):
    r = engine.extract_geometry(cad_files["box_stl"], ".stl")
    assert r.representation == "mesh"
    assert r.mesh.watertight is True
    assert r.mass.volume_mm3 == pytest.approx(ref.BOX_VOLUME, rel=1e-6)
    assert r.mass.surface_area_mm2 == pytest.approx(ref.BOX_AREA, rel=1e-6)
    assert r.wall_thickness.min_mm == pytest.approx(20.0, abs=1e-3)


def test_stl_does_not_invent_features(engine, cad_files):
    r = engine.extract_geometry(cad_files["box_stl"], ".stl")
    assert r.topology is None
    assert r.complexity is None
    assert r.oriented_box is None
    assert "no unit" in r.unit_note
    assert any("no feature data" in w for w in r.integrity.warnings)


def test_open_stl_withholds_volume_and_thickness(engine, cad_files):
    r = engine.extract_geometry(cad_files["open_stl"], ".stl")
    assert r.mesh.watertight is False
    assert r.integrity.closed is False
    assert r.mass.volume_mm3 is None
    assert r.mass.centroid is None
    assert r.wall_thickness is None
    # The surface that does exist is still measured.
    assert 0 < r.mass.surface_area_mm2 < ref.BOX_AREA
    assert any("not watertight" in w for w in r.integrity.warnings)


def test_corrupt_file_raises_actionable_error(engine, tmp_path):
    bad = tmp_path / "broken.step"
    bad.write_bytes(b"ISO-10303-21;\nnot actually a model")
    with pytest.raises(CadProcessingError, match="could not be read"):
        engine.extract_geometry(bad, ".step")


def test_file_without_shapes_raises(engine, tmp_path, geometryless_step_file):
    empty = tmp_path / "empty.step"
    empty.write_bytes(geometryless_step_file[1])
    with pytest.raises(CadProcessingError, match="no transferable geometry"):
        engine.extract_geometry(empty, ".step")


def test_complexity_is_bounded_and_explained(engine, cad_files):
    c = engine.extract_geometry(cad_files["plate_step"], ".step").complexity
    assert 0 <= c.index <= 100
    assert c.basis["faces"] == 7 and c.basis["through_holes"] == 1
    assert "not a standard metric" in c.note
    weights = [v for k, v in c.basis.items() if k.startswith("weight_")]
    assert math.isclose(sum(weights), 1.0)
