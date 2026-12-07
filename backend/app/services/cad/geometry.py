"""Structured geometry report.

The contract between the CAD engine and everything downstream of it: the
manufacturability rules (Goal 3), cost model (Goal 4) and reports (Goal 6) all read these fields rather than touching OCCT.

Two rules shape the schema:

* A value is either computed or absent. Anything the source data cannot
  support (volume of an open surface set, features of a triangle mesh) is
  `None` with a reason in `integrity.warnings` - never an estimate dressed up
  as a measurement.
* Sampled quantities say how they were sampled. Wall thickness carries its
  method and sample counts, so a reader can judge how far to trust it.

All lengths are millimetres.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SCHEMA_VERSION = 4


class Vec3(BaseModel):
    x: float
    y: float
    z: float


class BoundingBox(BaseModel):
    """Axis-aligned box in the model's own coordinate frame."""

    min: Vec3
    max: Vec3
    size: Vec3
    diagonal_mm: float
    volume_mm3: float


class OrientedBox(BaseModel):
    """Smallest box found around the part, independent of how it was modelled.

    Stock sizing depends on this rather than the axis-aligned box: a bracket
    drawn at an angle still needs only its true envelope of material.
    """

    sizes_mm: list[float] = Field(description="Edge lengths, largest first.")
    volume_mm3: float


class MassProperties(BaseModel):
    volume_mm3: float | None = Field(
        description="Only reported for closed solids; None for open geometry."
    )
    surface_area_mm2: float
    centroid: Vec3 | None
    bounding_box_fill_ratio: float | None = Field(
        description="Part volume / axis-aligned box volume. Low values mean "
        "much of the stock is removed."
    )
    area_to_volume_ratio_per_mm: float | None


class Topology(BaseModel):
    """Counts from the boundary representation. Mesh sources have none."""

    solids: int
    shells: int
    faces: int
    edges: int
    vertices: int
    through_holes: int | None = Field(
        description="Through openings of every shape - round holes, slots and "
        "cut-outs - as the topological genus of the closed part. Round holes are "
        "listed separately under `features`. Derived from the Euler-Poincare "
        "relation; through-holes and "
        "handles, derived exactly from the Euler-Poincare relation. Blind "
        "holes and pockets do not change it."
    )
    surface_types: dict[str, int]
    planar_face_fraction: float


class HoleFeature(BaseModel):
    diameter_mm: float
    depth_mm: float
    through: bool
    center: Vec3 | None = Field(default=None, description="Mid-depth point on the axis, model mm.")
    axis: Vec3 | None = None
    depth_to_diameter: float = Field(
        description="Deep holes are slow to drill and hard to keep straight; "
        "manufacturability rules compare this against process limits."
    )


class FlatFace(BaseModel):
    """The largest planar face. For a plate, its outline is the cut profile."""

    area_mm2: float
    outline_mm: float = Field(
        description="Total edge length: outer outline plus every cut-out."
    )
    loops: int = Field(description="Closed outlines; each is one pierce when cutting sheet.")


class CornerFeature(BaseModel):
    radius_mm: float
    point: Vec3 = Field(description="A point on the fillet surface, model mm.")


class VoidFeature(BaseModel):
    center: Vec3
    size_mm: float


class Features(BaseModel):
    """Machinable features, measured from the surfaces themselves."""

    holes: list[HoleFeature]
    hole_count: int
    smallest_hole_diameter_mm: float | None
    deepest_hole_ratio: float | None
    largest_flat_face: FlatFace | None = None
    internal_corners: list[CornerFeature] = []
    voids: list[VoidFeature] = []
    min_internal_corner_radius_mm: float | None = Field(
        description="Tightest internal corner. A cutter cannot be larger than "
        "this radius, so small values force small, slow tools."
    )


class ThicknessBin(BaseModel):
    from_mm: float
    to_mm: float
    count: int


class ThinSpot(BaseModel):
    """A sampled surface point and the wall thickness measured there."""

    point: Vec3
    thickness_mm: float


class WallThickness(BaseModel):
    method: str
    samples_requested: int
    samples_resolved: int
    min_mm: float
    p05_mm: float
    median_mm: float
    mean_mm: float
    max_mm: float
    histogram: list[ThicknessBin]
    thin_spots: list[ThinSpot] = Field(
        default=[],
        description="The thinnest sampled places, spread apart, for locating "
        "thin-wall findings on the part.",
    )
    note: str


class Complexity(BaseModel):
    index: float = Field(ge=0, le=100)
    band: Literal["low", "moderate", "high"]
    basis: dict[str, float]
    note: str


class MeshInfo(BaseModel):
    triangles: int
    linear_deflection_mm: float | None = Field(
        description="Max distance between the mesh and the exact surface. "
        "None when the source file already was the mesh."
    )
    watertight: bool | None


class Integrity(BaseModel):
    closed: bool
    valid_brep: bool | None
    healed: bool
    warnings: list[str]


class EngineInfo(BaseModel):
    kernel: str
    bindings: str
    bindings_version: str


class GeometryReport(BaseModel):
    schema_version: int = SCHEMA_VERSION
    source_format: Literal["step", "iges", "fcstd", "stl"]
    representation: Literal["brep", "mesh"]
    units: Literal["mm"] = "mm"
    unit_note: str
    source_note: str | None = Field(
        default=None,
        description="Which objects were measured, for files that hold more "
        "than the part itself (e.g. a FreeCAD project tree).",
    )

    bounding_box: BoundingBox
    oriented_box: OrientedBox | None
    mass: MassProperties
    topology: Topology | None
    features: Features | None
    wall_thickness: WallThickness | None
    complexity: Complexity | None
    mesh: MeshInfo
    integrity: Integrity

    engine: EngineInfo
    computed_in_ms: float
