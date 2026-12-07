"""Open CASCADE Technology CAD processor (Goal 2).

Turns a stored CAD file into a `GeometryReport`. Two paths, chosen by what the
file actually contains:

* STEP / IGES -> B-Rep. Volume, area, centroid, boxes and topology come from
  the exact surfaces. The part is then tessellated for wall-thickness ray
  casting, with the tessellation tolerance stated in the report.
* STL -> triangle mesh. Everything is computed from the triangles. An STL has
  no faces or features, so topology and complexity are not reported.

Nothing here estimates. A quantity the input cannot support is left `None`,
with the reason recorded in `integrity.warnings`.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from app.core.errors import CadProcessingError
from app.services.cad import mesh as meshes
from app.services.cad.complexity import complexity_from_topology
from app.services.cad.formats import format_for_extension
from app.services.cad.geometry import (
    BoundingBox,
    EngineInfo,
    CornerFeature,
    Features,
    FlatFace,
    HoleFeature,
    VoidFeature,
    GeometryReport,
    Integrity,
    MassProperties,
    MeshInfo,
    OrientedBox,
    Topology,
    Vec3,
)
from app.services.cad.occt import bindings_version, occt_available

# Enough samples for a stable median and 5th percentile, while ray casting a
# typical machined part stays well under a second.
THICKNESS_SAMPLES = 600

_OPEN_WARNING = (
    "The geometry is not a closed solid, so volume, centroid, wall thickness "
    "and through-hole count are not reported. Export the part as a solid body."
)


class OcctCadProcessor:
    def __init__(self, *, thickness_samples: int = THICKNESS_SAMPLES) -> None:
        self.thickness_samples = thickness_samples

    def supports(self, extension: str) -> bool:
        return format_for_extension(extension) is not None and occt_available()

    def extract_geometry(self, file_path: Path, extension: str) -> GeometryReport:
        fmt = format_for_extension(extension)
        if fmt is None:
            raise CadProcessingError(f"'{extension}' is not a supported CAD format.")
        if not file_path.is_file():
            raise CadProcessingError("The stored model file is missing.")

        from app.services.cad.occt.loader import silence_occt

        silence_occt()
        started = time.perf_counter()
        if fmt.key == "stl":
            report = self._from_mesh(file_path)
        else:
            report = self._from_brep(file_path, fmt.key)
        report.computed_in_ms = round((time.perf_counter() - started) * 1000, 1)
        return report

    def view_mesh(self, file_path: Path, extension: str) -> meshes.TriangleMesh:
        """Triangles for the 3D viewer, wound to face out of the material.

        Coarser than the analysis tessellation: it only has to look right, and a
        lighter mesh keeps the browser responsive.
        """
        fmt = format_for_extension(extension)
        if fmt is None:
            raise CadProcessingError(f"'{extension}' is not a supported CAD format.")
        if not file_path.is_file():
            raise CadProcessingError("The stored model file is missing.")

        from app.services.cad.occt.loader import read_stl, silence_occt

        silence_occt()
        if fmt.key == "stl":
            raw = read_stl(file_path)
            extent = float(np.linalg.norm(np.ptp(raw.vertices, axis=0)))
            return meshes.weld(raw, tolerance=max(extent * 1e-8, 1e-9))

        from app.services.cad.occt import brep

        shape = self._load_brep(file_path, fmt.key).shape
        lo, hi = brep.axis_aligned_box(shape)
        deflection = float(np.clip(np.linalg.norm(hi - lo) * 2e-3, 0.01, 1.0))
        view = brep.tessellate(shape, linear_deflection=deflection)
        if not len(view.triangles):
            raise CadProcessingError("The model produced no surface to display.")
        return view

    @staticmethod
    def _load_brep(path: Path, source: str):
        from app.services.cad.occt.freecad import read_fcstd
        from app.services.cad.occt.loader import read_iges, read_step

        readers = {"step": read_step, "iges": read_iges, "fcstd": read_fcstd}
        return readers[source](path)

    # --- B-Rep: STEP, IGES and FreeCAD ------------------------------------------
    def _from_brep(self, path: Path, source: str) -> GeometryReport:
        from app.services.cad.occt import brep

        loaded = self._load_brep(path, source)
        shape = loaded.shape
        warnings = list(loaded.warnings)

        lo, hi = brep.axis_aligned_box(shape)
        bbox = _bounding_box(lo, hi)
        topo = brep.topology(shape)
        area = brep.surface_area(shape)

        volume = centroid = None
        if topo.closed:
            volume, centroid = brep.volume_and_centroid(shape)
            if volume < 0:
                # An inside-out solid integrates negative; the magnitude is
                # still the enclosed volume.
                volume = -volume
                warnings.append(
                    "The solid's faces are oriented inward; volume is "
                    "reported as its magnitude."
                )
        else:
            warnings.append(_OPEN_WARNING)

        sizes = brep.oriented_box_sizes(shape)

        # The tessellation only feeds the thickness ray caster; its deflection
        # bounds how far the triangles may sit from the true surface.
        deflection = float(np.clip(bbox.diagonal_mm * 1e-3, 0.005, 0.5))
        tessellation = brep.tessellate(shape, linear_deflection=deflection)

        thickness = None
        if topo.closed and len(tessellation.triangles):
            thickness = meshes.wall_thickness(
                tessellation,
                samples=self.thickness_samples,
                outward=meshes.signed_volume(tessellation) > 0,
                resolution_note=(
                    f"Rays are cast against a tessellation within "
                    f"{deflection:.3g} mm of the exact surface."
                ),
            )

        from app.services.cad.occt import features as feature_finder

        found = feature_finder.extract(shape) if topo.closed else None
        planar = topo.surface_types.get("plane", 0)
        return GeometryReport(
            source_format=source,
            representation="brep",
            unit_note=(
                "FreeCAD stores geometry in millimetres."
                if source == "fcstd"
                else "Converted to millimetres from the length unit declared in the file."
            ),
            source_note=loaded.source_note,
            bounding_box=bbox,
            oriented_box=OrientedBox(
                sizes_mm=[_r(s) for s in sizes],
                volume_mm3=_r(float(np.prod(sizes))),
            ),
            mass=_mass(volume, area, centroid, bbox),
            topology=Topology(
                solids=topo.solids,
                shells=topo.shells,
                faces=topo.faces,
                edges=topo.edges,
                vertices=topo.vertices,
                through_holes=topo.genus,
                surface_types=topo.surface_types,
                planar_face_fraction=_r(planar / topo.faces) if topo.faces else 0.0,
            ),
            features=_features(found),
            wall_thickness=thickness,
            complexity=(
                complexity_from_topology(
                    faces=topo.faces,
                    surface_types=topo.surface_types,
                    through_holes=topo.genus,
                )
                if topo.faces
                else None
            ),
            mesh=MeshInfo(
                triangles=len(tessellation.triangles),
                linear_deflection_mm=deflection,
                watertight=None,
            ),
            integrity=Integrity(
                closed=topo.closed,
                valid_brep=brep.is_valid(shape),
                healed=loaded.healed,
                warnings=warnings,
            ),
            engine=_engine(),
            computed_in_ms=0.0,
        )

    # --- Mesh: STL -------------------------------------------------------------
    def _from_mesh(self, path: Path) -> GeometryReport:
        from app.services.cad.occt.loader import read_stl

        raw = read_stl(path)
        lo, hi = raw.vertices.min(axis=0), raw.vertices.max(axis=0)
        bbox = _bounding_box(lo, hi)

        welded = meshes.weld(raw, tolerance=max(bbox.diagonal_mm * 1e-8, 1e-9))
        watertight = meshes.is_watertight(welded)
        area = meshes.surface_area(welded)

        warnings = [
            "STL is a triangle mesh with no feature data, so topology, "
            "through-holes and the complexity index cannot be derived."
        ]
        volume = centroid = thickness = None
        if watertight:
            signed = meshes.signed_volume(welded)
            volume = abs(signed)
            c = meshes.centroid(welded)
            centroid = Vec3(x=float(c[0]), y=float(c[1]), z=float(c[2]))
            thickness = meshes.wall_thickness(
                welded,
                samples=self.thickness_samples,
                outward=signed > 0,
                resolution_note="Rays are cast against the STL triangles as supplied.",
            )
        else:
            warnings.append(
                "The mesh is not watertight (it has open or non-manifold "
                "edges), so volume, centroid and wall thickness are not reported."
            )

        return GeometryReport(
            source_format="stl",
            representation="mesh",
            unit_note="STL files carry no unit; coordinates are taken as millimetres.",
            bounding_box=bbox,
            oriented_box=None,
            mass=_mass(volume, area, centroid, bbox),
            topology=None,
            features=None,
            wall_thickness=thickness,
            complexity=None,
            mesh=MeshInfo(
                triangles=len(welded.triangles),
                linear_deflection_mm=None,
                watertight=watertight,
            ),
            integrity=Integrity(
                closed=watertight, valid_brep=None, healed=False, warnings=warnings
            ),
            engine=_engine(),
            computed_in_ms=0.0,
        )


# --- shared helpers --------------------------------------------------------------
def _bounding_box(lo: np.ndarray, hi: np.ndarray) -> BoundingBox:
    size = hi - lo
    if not np.all(np.isfinite(size)) or np.all(size <= 0):
        raise CadProcessingError(
            "The model has no measurable extent.",
            detail="Its bounding box is empty, which usually means the file "
            "contains no real geometry.",
        )
    return BoundingBox(
        min=_vec(lo),
        max=_vec(hi),
        size=_vec(size),
        diagonal_mm=_r(float(np.linalg.norm(size))),
        volume_mm3=_r(float(np.prod(size))),
    )


def _mass(volume, area: float, centroid: Vec3 | None, bbox: BoundingBox) -> MassProperties:
    return MassProperties(
        volume_mm3=None if volume is None else _r(volume),
        surface_area_mm2=_r(area),
        centroid=None if centroid is None else _vec((centroid.x, centroid.y, centroid.z)),
        bounding_box_fill_ratio=(
            _r(volume / bbox.volume_mm3) if volume and bbox.volume_mm3 > 0 else None
        ),
        area_to_volume_ratio_per_mm=_r(area / volume) if volume else None,
    )


def _features(found) -> Features | None:
    if found is None:
        return None
    holes = [
        HoleFeature(
            diameter_mm=_r(h.diameter_mm),
            depth_mm=_r(h.depth_mm),
            through=h.through,
            depth_to_diameter=_r(h.depth_mm / h.diameter_mm),
            center=_vec(h.center),
            axis=_vec(h.axis),
        )
        for h in found.holes
    ]
    return Features(
        holes=holes,
        hole_count=len(holes),
        smallest_hole_diameter_mm=min((h.diameter_mm for h in holes), default=None),
        deepest_hole_ratio=max((h.depth_to_diameter for h in holes), default=None),
        largest_flat_face=(
            FlatFace(
                area_mm2=_r(found.largest_flat_face.area_mm2),
                outline_mm=_r(found.largest_flat_face.outline_mm),
                loops=found.largest_flat_face.loops,
            )
            if found.largest_flat_face
            else None
        ),
        min_internal_corner_radius_mm=(
            _r(found.min_internal_corner_radius_mm)
            if found.min_internal_corner_radius_mm is not None
            else None
        ),
        internal_corners=[
            CornerFeature(radius_mm=_r(c.radius_mm), point=_vec(c.point)) for c in found.corners
        ],
        voids=[VoidFeature(center=_vec(v.center), size_mm=_r(v.size_mm)) for v in found.voids],
    )


def _engine() -> EngineInfo:
    return EngineInfo(
        kernel="Open CASCADE Technology",
        bindings="OCP (cadquery-ocp)",
        bindings_version=bindings_version(),
    )


def _vec(values) -> Vec3:
    return Vec3(x=_r(values[0]), y=_r(values[1]), z=_r(values[2]))


def _r(value: float) -> float:
    """Strip floating-point noise (50.00000000000001) without losing precision.

    12 significant figures keeps exact kernel results exact. Rounding for
    display is the UI's job; the stored report keeps what was computed.
    """
    return float(f"{float(value):.12g}")
