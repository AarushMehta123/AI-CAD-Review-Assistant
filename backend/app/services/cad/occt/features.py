"""Machining features extracted from the boundary representation.

Design-for-manufacturing rules need more than totals: whether a hole is 3 mm
or 30 mm, how deep it is relative to its diameter, and how tight the internal
corners are. Those come from the surfaces themselves.

Classification rules, all geometric rather than name-based:

* A cylindrical face whose normal points *towards* its own axis has material
  on the outside of it: it bounds a hole or a pocket corner. A normal pointing
  away bounds a boss or an external fillet.
* A full 360-degree internal cylinder is a hole; a partial sweep is a corner
  fillet, whose radius limits the cutter that can reach into the corner.
* A hole is through rather than blind when the solid ends at both ends of its
  axis.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# A sweep this close to a full turn is treated as a complete cylinder.
_FULL_TURN = math.radians(350)
# Point-in-solid classification tolerance, millimetres.
_CLASSIFIER_TOLERANCE = 1e-4


@dataclass(frozen=True)
class Hole:
    diameter_mm: float
    depth_mm: float
    through: bool
    # Midpoint of the hole on its axis, and the axis direction, in model mm.
    # Only used to show the hole in the viewer; never in a calculation.
    center: tuple[float, float, float] = (0.0, 0.0, 0.0)
    axis: tuple[float, float, float] = (0.0, 0.0, 1.0)


@dataclass(frozen=True)
class Corner:
    """An internal corner fillet: a partial cylinder with material outside."""

    radius_mm: float
    # A point on the fillet surface itself, where a marker belongs.
    point: tuple[float, float, float]


@dataclass(frozen=True)
class Void:
    """A sealed internal cavity: a shell inside the part's outer skin."""

    center: tuple[float, float, float]
    size_mm: float


@dataclass(frozen=True)
class FlatFace:
    area_mm2: float
    # Total edge length of the face: its outer outline plus every cut-out.
    outline_mm: float
    loops: int


@dataclass(frozen=True)
class Features:
    holes: list[Hole]
    min_internal_corner_radius_mm: float | None
    largest_flat_face: FlatFace | None
    corners: list[Corner] = ()
    voids: list[Void] = ()


def extract(shape) -> Features:
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.BRepTools import BRepTools
    from OCP.GeomAbs import GeomAbs_SurfaceType
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    classifier = BRepClass3d_SolidClassifier(shape)
    holes: list[Hole] = []
    corners: list[Corner] = []

    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = TopoDS.Face(explorer.Current())
        explorer.Next()

        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_SurfaceType.GeomAbs_Cylinder:
            continue

        umin, umax, vmin, vmax = BRepTools.UVBounds_s(face)
        cylinder = surface.Cylinder()
        radius = float(cylinder.Radius())
        length = float(vmax - vmin)
        if radius <= 0 or length <= 0:
            continue
        if not _faces_inward(face, surface, (umin + umax) / 2, (vmin + vmax) / 2):
            continue  # a boss or external fillet, not a hole or pocket corner

        if (umax - umin) >= _FULL_TURN:
            axis = cylinder.Axis()
            # The parameter v runs along the axis, so its midpoint is mid-depth.
            mid = axis.Location().Translated(_vec(axis.Direction(), (vmin + vmax) / 2))
            holes.append(
                Hole(
                    diameter_mm=2 * radius,
                    depth_mm=length,
                    through=_is_through(classifier, cylinder, vmin, vmax),
                    center=(mid.X(), mid.Y(), mid.Z()),
                    axis=(axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()),
                )
            )
        else:
            point = surface.Value((umin + umax) / 2, (vmin + vmax) / 2)
            corners.append(Corner(radius_mm=radius, point=(point.X(), point.Y(), point.Z())))

    holes.sort(key=lambda h: (h.diameter_mm, h.depth_mm))
    corners.sort(key=lambda c: c.radius_mm)
    return Features(
        holes=holes,
        min_internal_corner_radius_mm=corners[0].radius_mm if corners else None,
        largest_flat_face=_largest_flat_face(shape),
        corners=corners,
        voids=_voids(shape),
    )


def _vec(direction, length: float):
    from OCP.gp import gp_Vec

    return gp_Vec(direction).Multiplied(length)


def _voids(shape) -> list[Void]:
    """Every shell except the outer skin, which is the one with the largest box."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer

    shells = []
    explorer = TopExp_Explorer(shape, TopAbs_SHELL)
    while explorer.More():
        box = Bnd_Box()
        BRepBndLib.Add_s(explorer.Current(), box)
        lo, hi = box.CornerMin(), box.CornerMax()
        shells.append(((lo.X(), lo.Y(), lo.Z()), (hi.X(), hi.Y(), hi.Z())))
        explorer.Next()
    if len(shells) < 2:
        return []

    def volume(bounds):
        (a, b, c), (x, y, z) = bounds
        return (x - a) * (y - b) * (z - c)

    outer = max(shells, key=volume)
    voids = []
    for lo, hi in shells:
        if (lo, hi) == outer:
            continue
        center = tuple((l + h) / 2 for l, h in zip(lo, hi))
        size = max(h - l for l, h in zip(lo, hi))
        voids.append(Void(center=center, size_mm=size))
    return voids


def _largest_flat_face(shape) -> FlatFace | None:
    """The biggest planar face and the length of its outline.

    For a plate this is the profile a laser or waterjet follows: the outline
    length is the cut length, and each loop is one pierce.
    """
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAbs import GeomAbs_SurfaceType
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_FACE, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    best: FlatFace | None = None
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = TopoDS.Face(explorer.Current())
        explorer.Next()
        if BRepAdaptor_Surface(face).GetType() != GeomAbs_SurfaceType.GeomAbs_Plane:
            continue

        area = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, area)
        if best is not None and area.Mass() <= best.area_mm2:
            continue

        outline = GProp_GProps()
        BRepGProp.LinearProperties_s(face, outline)
        loops = 0
        wires = TopExp_Explorer(face, TopAbs_WIRE)
        while wires.More():
            loops += 1
            wires.Next()
        best = FlatFace(area_mm2=float(area.Mass()), outline_mm=float(outline.Mass()), loops=loops)
    return best


def _faces_inward(face, surface, u: float, v: float) -> bool:
    """True when the surface normal points towards the cylinder's axis.

    Derived from the surface derivatives rather than the stored face
    orientation, so it stays correct for shapes assembled from other tools.
    """
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt, gp_Vec

    point = gp_Pnt()
    d_u, d_v = gp_Vec(), gp_Vec()
    surface.D1(u, v, point, d_u, d_v)
    normal = d_u.Crossed(d_v)
    if face.Orientation() == TopAbs_REVERSED:
        normal.Reverse()

    axis = surface.Cylinder().Axis()
    origin, direction = axis.Location(), axis.Direction()
    to_point = gp_Vec(origin, point)
    along = to_point.Dot(gp_Vec(direction))
    # Radial component: from the axis out to the surface point.
    radial = to_point.Subtracted(gp_Vec(direction).Multiplied(along))
    if radial.Magnitude() < 1e-9:
        return False
    return normal.Dot(radial) < 0


def _is_through(classifier, cylinder, vmin: float, vmax: float) -> bool:
    """A hole is through when the solid ends just beyond both of its ends."""
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt, gp_Vec

    axis = cylinder.Axis()
    origin = gp_Vec(axis.Location().X(), axis.Location().Y(), axis.Location().Z())
    direction = gp_Vec(axis.Direction())
    reach = max((vmax - vmin) * 0.02, 0.05)

    for offset in (vmin - reach, vmax + reach):
        beyond = origin.Added(direction.Multiplied(offset))
        classifier.Perform(gp_Pnt(beyond.X(), beyond.Y(), beyond.Z()), _CLASSIFIER_TOLERANCE)
        if classifier.State() == TopAbs_IN:
            return False  # still inside material: the hole is blind
    return True
