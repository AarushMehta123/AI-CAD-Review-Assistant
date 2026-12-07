"""Design-for-manufacturing rules: each threshold, checked at its boundary."""

from __future__ import annotations

import pytest

from app.models.domain import AnalysisConfig
from app.models.enums import AnalysisModule, ManufacturingProcess as P
from app.services.analysis.dfm.models import Severity
from app.services.analysis.dfm.rules import evaluate


def geometry(**overrides) -> dict:
    """A healthy 100 x 60 x 20 aluminium-sized part; override to break it."""
    base = {
        "source_format": "step",
        "representation": "brep",
        "bounding_box": {"size": {"x": 100.0, "y": 60.0, "z": 20.0}, "volume_mm3": 120_000.0},
        "oriented_box": {"sizes_mm": [100.0, 60.0, 20.0], "volume_mm3": 120_000.0},
        "mass": {"volume_mm3": 100_000.0, "surface_area_mm2": 18_400.0, "bounding_box_fill_ratio": 0.83},
        "topology": {"faces": 8, "shells": 1, "through_holes": 1, "planar_face_fraction": 0.9},
        "features": {
            "holes": [{"diameter_mm": 10.0, "depth_mm": 20.0, "through": True}],
            "smallest_hole_diameter_mm": 10.0,
            "deepest_hole_ratio": 2.0,
            "min_internal_corner_radius_mm": 5.0,
        },
        "wall_thickness": {"min_mm": 5.0, "p05_mm": 5.0, "median_mm": 6.0, "max_mm": 20.0},
        "integrity": {"closed": True},
        "complexity": {"index": 25.0},
    }
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            base[key] = {**base[key], **value}
        else:
            base[key] = value
    return base


def config(process=P.CNC_MACHINING, material="al_6061_t6", quantity=10) -> AnalysisConfig:
    return AnalysisConfig(
        material_id=material, process=process, quantity=quantity,
        modules=[AnalysisModule.MANUFACTURABILITY],
    )


def ids(findings) -> set[str]:
    return {f.id for f in findings}


def find(findings, finding_id):
    return next(f for f in findings if f.id == finding_id)


# --- a sound part raises nothing ------------------------------------------------
def test_healthy_part_has_no_findings():
    assert evaluate(geometry(), config()) == []


# --- walls ------------------------------------------------------------------------
def test_thin_walls_are_high_severity():
    findings = evaluate(geometry(wall_thickness={"min_mm": 0.4, "p05_mm": 0.5}), config())
    thin = find(findings, "thin_wall")
    assert thin.severity is Severity.HIGH
    assert thin.measured.value == 0.5
    assert thin.limit.value == 0.8  # CNC limit, reported with the finding


def test_a_single_thin_spot_is_only_medium():
    """One thin sample is a local feature, not a thin part."""
    findings = evaluate(geometry(wall_thickness={"min_mm": 0.6, "p05_mm": 3.0}), config())
    assert find(findings, "local_thin_wall").severity is Severity.MEDIUM


def test_moulding_flags_thick_and_uneven_walls():
    findings = evaluate(
        geometry(wall_thickness={"min_mm": 1.5, "p05_mm": 1.5, "median_mm": 6.0}),
        config(P.INJECTION_MOLDING, material="abs", quantity=5000),
    )
    assert {"thick_wall_moulding", "uneven_wall_moulding"} <= ids(findings)


# --- features ---------------------------------------------------------------------
def test_small_holes_are_flagged_against_the_process_limit():
    findings = evaluate(
        geometry(features={"smallest_hole_diameter_mm": 1.2, "holes": [{"diameter_mm": 1.2, "depth_mm": 3.0, "through": True}]}),
        config(P.FDM_3D_PRINTING, material="pla"),
    )
    small = find(findings, "small_hole")
    assert small.limit.value == 2.0
    assert "EDM" in small.suggestion or "laser" in small.suggestion


def test_deep_holes_are_flagged():
    findings = evaluate(geometry(features={"deepest_hole_ratio": 9.0}), config())
    assert find(findings, "deep_hole").limit.value == 5.0


def test_tight_internal_corner_reports_the_usable_cutter():
    findings = evaluate(geometry(features={"min_internal_corner_radius_mm": 0.5}), config())
    corner = find(findings, "tight_internal_corner")
    assert "1.00 mm" in corner.detail  # twice the 0.5 mm radius


def test_blind_holes_flagged_for_powder_processes_only():
    blind = geometry(features={"holes": [{"diameter_mm": 8.0, "depth_mm": 5.0, "through": False}]})
    assert "blind_holes_powder" in ids(evaluate(blind, config(P.SLS_3D_PRINTING, material="nylon_pa12")))
    assert "blind_holes_powder" not in ids(evaluate(blind, config(P.CNC_MACHINING)))


# --- process and material fit -------------------------------------------------------
def test_metal_cannot_be_printed_on_a_polymer_process():
    findings = evaluate(geometry(), config(P.FDM_3D_PRINTING, material="al_6061_t6"))
    mismatch = find(findings, "material_process_mismatch")
    assert mismatch.severity is Severity.HIGH
    assert "Aluminum" in mismatch.title


def test_polymer_on_cnc_is_fine():
    assert "material_process_mismatch" not in ids(evaluate(geometry(), config(P.CNC_MACHINING, material="abs")))


def test_part_larger_than_the_envelope_is_high_severity():
    oversize = geometry(oriented_box={"sizes_mm": [900.0, 60.0, 20.0]})
    assert find(evaluate(oversize, config()), "exceeds_envelope").severity is Severity.HIGH


def test_enclosed_void_severity_depends_on_the_process():
    sealed = geometry(topology={"shells": 2})
    assert find(evaluate(sealed, config(P.CNC_MACHINING)), "enclosed_void").severity is Severity.HIGH
    assert find(evaluate(sealed, config(P.INJECTION_MOLDING, material="abs", quantity=5000)), "enclosed_void").severity is Severity.HIGH
    # Additive can build it; the trapped material is a finishing problem.
    assert find(evaluate(sealed, config(P.SLS_3D_PRINTING, material="nylon_pa12")), "enclosed_void").severity is Severity.LOW


def test_laser_cutting_needs_a_thin_flat_plate():
    block = geometry()  # 100 x 60 x 20 is a block, not sheet
    assert "not_sheet_like" in ids(evaluate(block, config(P.SHEET_LASER_CUTTING, material="steel_1018")))

    sheet = geometry(
        oriented_box={"sizes_mm": [100.0, 60.0, 3.0]},
        bounding_box={"size": {"x": 100.0, "y": 60.0, "z": 3.0}},
        wall_thickness={"min_mm": 3.0, "p05_mm": 3.0, "median_mm": 3.0, "max_mm": 100.0},
    )
    assert "not_sheet_like" not in ids(evaluate(sheet, config(P.SHEET_LASER_CUTTING, material="steel_1018")))


def test_machining_away_most_of_the_block_is_flagged():
    wasteful = geometry(mass={"volume_mm3": 10_000.0})  # 8% of the stock
    removal = find(evaluate(wasteful, config()), "high_material_removal")
    assert removal.measured.value == pytest.approx(91.7, abs=0.1)


def test_slender_parts_are_flagged():
    slender = geometry(oriented_box={"sizes_mm": [400.0, 30.0, 4.0]})
    assert find(evaluate(slender, config()), "slender_part").measured.value == 100.0


# --- economics and analysis limits ---------------------------------------------------
def test_moulding_below_break_even_quantity_is_flagged():
    assert "moulding_low_quantity" in ids(evaluate(geometry(), config(P.INJECTION_MOLDING, material="abs", quantity=50)))
    assert "moulding_low_quantity" not in ids(evaluate(geometry(), config(P.INJECTION_MOLDING, material="abs", quantity=5000)))


def test_printing_in_high_volume_suggests_moulding():
    assert "printing_high_quantity" in ids(evaluate(geometry(), config(P.FDM_3D_PRINTING, material="pla", quantity=5000)))


def test_mesh_and_custom_material_limits_are_declared_not_hidden():
    findings = evaluate(geometry(representation="mesh", features=None, topology=None), config(material="custom"))
    assert {"mesh_source", "custom_material"} <= ids(findings)
    assert all(f.severity is Severity.INFO for f in findings)


def test_open_geometry_is_reported():
    findings = evaluate(geometry(integrity={"closed": False}), config())
    assert find(findings, "not_closed").severity is Severity.MEDIUM


def test_unmodelled_process_says_so():
    findings = evaluate(geometry(), config(P.OTHER))
    assert ids(findings) == {"process_not_modelled"}


def test_findings_are_ordered_worst_first():
    broken = geometry(
        wall_thickness={"min_mm": 0.2, "p05_mm": 0.3},
        features={"smallest_hole_diameter_mm": 0.5, "deepest_hole_ratio": 20.0,
                  "min_internal_corner_radius_mm": 0.3,
                  "holes": [{"diameter_mm": 0.5, "depth_mm": 10.0, "through": True}]},
    )
    severities = [f.severity for f in evaluate(broken, config())]
    assert severities == sorted(severities, key=lambda s: ["high", "medium", "low", "info"].index(s.value))


def test_sheet_is_not_faulted_for_being_thin():
    """Regression: a 3 mm laser-cut plate was flagged as a slender part."""
    plate = geometry(
        oriented_box={"sizes_mm": [120.0, 80.0, 3.0]},
        bounding_box={"size": {"x": 120.0, "y": 80.0, "z": 3.0}},
        wall_thickness={"min_mm": 3.0, "p05_mm": 3.0, "median_mm": 3.0, "max_mm": 120.0},
        # A hole through 3 mm sheet is 3 mm deep.
        features={"holes": [{"diameter_mm": 6.0, "depth_mm": 3.0, "through": True}],
                  "smallest_hole_diameter_mm": 6.0, "deepest_hole_ratio": 0.5},
    )
    assert evaluate(plate, config(P.SHEET_LASER_CUTTING, material="steel_1018")) == []
    # The same proportions are still a concern on a mill.
    assert "slender_part" in ids(evaluate(plate, config(P.CNC_MACHINING)))
