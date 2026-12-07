"""Process capability limits used by the manufacturability rules.

Nominal industry guideline values for preliminary screening, not the
specification of any particular machine or supplier. A real shop's limits vary
with tooling, material and tolerance class, so every rule reports the limit it
used alongside the measurement, and the report says these are guidelines.

Sources are standard design-for-manufacturing practice: typical 3-axis milling
tooling, common desktop and industrial additive machines, and general
injection-moulding wall and cooling guidance.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.models.enums import ManufacturingProcess as Process


@dataclass(frozen=True)
class ProcessLimits:
    label: str
    # Thinnest wall the process reliably produces, millimetres.
    min_wall_mm: float
    # Smallest practical hole diameter, millimetres.
    min_hole_diameter_mm: float
    # Depth-to-diameter ratio beyond which holes need special tooling.
    max_hole_depth_ratio: float
    # Typical working envelope, millimetres (largest first).
    envelope_mm: tuple[float, float, float]
    # Materials the process cannot use, by catalogue category.
    excluded_material_categories: tuple[str, ...] = ()
    # Tightest internal corner radius a standard cutter can reach.
    min_internal_corner_radius_mm: float | None = None
    # Wall variation (max/min) above which moulded parts sink or warp.
    max_wall_variation: float | None = None
    notes: tuple[str, ...] = field(default_factory=tuple)


LIMITS: dict[Process, ProcessLimits] = {
    Process.CNC_MACHINING: ProcessLimits(
        label="CNC machining",
        min_wall_mm=0.8,
        min_hole_diameter_mm=1.0,
        max_hole_depth_ratio=5.0,
        envelope_mm=(500.0, 400.0, 300.0),
        min_internal_corner_radius_mm=1.0,
        notes=("Depth ratios above 5 need peck drilling or gun drills.",),
    ),
    Process.FDM_3D_PRINTING: ProcessLimits(
        label="FDM 3D printing",
        min_wall_mm=0.8,
        min_hole_diameter_mm=2.0,
        max_hole_depth_ratio=12.0,
        envelope_mm=(300.0, 250.0, 250.0),
        excluded_material_categories=("Metal",),
        notes=("Printed holes shrink; ream or model them oversize.",),
    ),
    Process.SLA_3D_PRINTING: ProcessLimits(
        label="SLA 3D printing",
        min_wall_mm=0.6,
        min_hole_diameter_mm=0.8,
        max_hole_depth_ratio=10.0,
        envelope_mm=(175.0, 145.0, 145.0),
        excluded_material_categories=("Metal",),
    ),
    Process.SLS_3D_PRINTING: ProcessLimits(
        label="SLS 3D printing",
        min_wall_mm=0.7,
        min_hole_diameter_mm=1.5,
        max_hole_depth_ratio=10.0,
        envelope_mm=(330.0, 330.0, 600.0),
        excluded_material_categories=("Metal",),
        notes=("Blind holes trap unsintered powder and need an escape route.",),
    ),
    Process.INJECTION_MOLDING: ProcessLimits(
        label="Injection moulding",
        min_wall_mm=1.0,
        min_hole_diameter_mm=1.0,
        max_hole_depth_ratio=6.0,
        envelope_mm=(400.0, 400.0, 300.0),
        excluded_material_categories=("Metal",),
        max_wall_variation=2.0,
        notes=(
            "Walls thicker than about 4 mm cool slowly and sink.",
            "Draft angles and parting lines are not checked yet.",
        ),
    ),
    Process.SHEET_LASER_CUTTING: ProcessLimits(
        label="Sheet laser cutting",
        min_wall_mm=0.5,
        min_hole_diameter_mm=1.0,
        max_hole_depth_ratio=1.0,
        envelope_mm=(3000.0, 1500.0, 20.0),
        notes=("Cuts flat sheet only: the part must be a constant-thickness plate.",),
    ),
}

# Holes smaller than the drill limit but larger than this can still be made by
# EDM or laser, so the advice differs.
EDM_FLOOR_MM = 0.2
