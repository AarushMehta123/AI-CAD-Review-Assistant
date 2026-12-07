"""Measurements taken directly from an OCCT boundary representation.

These are exact to the kernel's tolerance - integrals over the true surfaces,
not over a tessellation - which is why STEP is the preferred input.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.services.cad.geometry import Vec3
from app.services.cad.mesh import TriangleMesh

_SURFACE_NAMES = {
    "GeomAbs_Plane": "plane",
    "GeomAbs_Cylinder": "cylinder",
    "GeomAbs_Cone": "cone",
    "GeomAbs_Sphere": "sphere",
    "GeomAbs_Torus": "torus",
    "GeomAbs_BezierSurface": "bezier",
    "GeomAbs_BSplineSurface": "bspline",
    "GeomAbs_SurfaceOfRevolution": "revolution",
    "GeomAbs_SurfaceOfExtrusion": "extrusion",
    "GeomAbs_OffsetSurface": "offset",
    "GeomAbs_OtherSurface": "other",
}


@dataclass(frozen=True)
class BRepTopology:
    solids: int
    shells: int
    faces: int
    edges: int
    vertices: int
    wires: int
    closed: bool
    genus: int | None
    surface_types: dict[str, int]


def volume_and_centroid(shape) -> tuple[float, Vec3]:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    c = props.CentreOfMass()
    return float(props.Mass()), Vec3(x=c.X(), y=c.Y(), z=c.Z())


def surface_area(shape) -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, props)
    return float(props.Mass())


def axis_aligned_box(shape) -> tuple[np.ndarray, np.ndarray]:
    """Tight box: `AddOptimal` measures the geometry, not control points."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    box = Bnd_Box()
    box.SetGap(0.0)
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return np.array([lo.X(), lo.Y(), lo.Z()]), np.array([hi.X(), hi.Y(), hi.Z()])


def oriented_box_sizes(shape) -> list[float]:
    from OCP.Bnd import Bnd_OBB
    from OCP.BRepBndLib import BRepBndLib

    obb = Bnd_OBB()
    # isTriangulationUsed=False, isOptimal=True, isShapeToleranceUsed=False:
    # measure the exact geometry and search for the tightest orientation.
    BRepBndLib.AddOBB_s(shape, obb, False, True, False)
    return sorted((2 * obb.XHSize(), 2 * obb.YHSize(), 2 * obb.ZHSize()), reverse=True)


def is_valid(shape) -> bool:
    from OCP.BRepCheck import BRepCheck_Analyzer

    return bool(BRepCheck_Analyzer(shape).IsValid())


def topology(shape) -> BRepTopology:
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.TopAbs import (
        TopAbs_EDGE,
        TopAbs_FACE,
        TopAbs_SHELL,
        TopAbs_SOLID,
        TopAbs_VERTEX,
        TopAbs_WIRE,
    )
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    counts = {
        kind: _unique_count(shape, kind)
        for kind in (TopAbs_SOLID, TopAbs_SHELL, TopAbs_FACE, TopAbs_EDGE, TopAbs_VERTEX, TopAbs_WIRE)
    }
    solids, shells = counts[TopAbs_SOLID], counts[TopAbs_SHELL]
    faces, edges = counts[TopAbs_FACE], counts[TopAbs_EDGE]
    vertices, wires = counts[TopAbs_VERTEX], counts[TopAbs_WIRE]

    closed = solids > 0 and shells > 0
    explorer = TopExp_Explorer(shape, TopAbs_SHELL)
    while closed and explorer.More():
        closed = BRep_Tool.IsClosed_s(TopoDS.Shell(explorer.Current()))
        explorer.Next()

    types: dict[str, int] = {}
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        kind = BRepAdaptor_Surface(TopoDS.Face(explorer.Current())).GetType()
        name = _SURFACE_NAMES.get(kind.name, "other")
        types[name] = types.get(name, 0) + 1
        explorer.Next()

    return BRepTopology(
        solids=solids,
        shells=shells,
        faces=faces,
        edges=edges,
        vertices=vertices,
        wires=wires,
        closed=closed,
        genus=_genus(vertices, edges, faces, wires, shells) if closed else None,
        surface_types=dict(sorted(types.items(), key=lambda kv: -kv[1])),
    )


def tessellate(shape, *, linear_deflection: float) -> TriangleMesh:
    """Triangulate every face, with winding facing out of the material.

    OCCT stores each face's triangles in the face's own parameter orientation;
    a reversed face must have its winding flipped for normals to point out.
    """
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS

    BRepMesh_IncrementalMesh(shape, linear_deflection, False, 0.35, True)

    vertex_blocks: list[np.ndarray] = []
    triangle_blocks: list[np.ndarray] = []
    offset = 0

    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = TopoDS.Face(explorer.Current())
        explorer.Next()

        location = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, location)
        if tri is None or tri.NbTriangles() == 0:
            continue

        transform = location.Transformation()
        nodes = np.empty((tri.NbNodes(), 3))
        for i in range(1, tri.NbNodes() + 1):
            p = tri.Node(i).Transformed(transform)
            nodes[i - 1] = (p.X(), p.Y(), p.Z())

        indices = np.array(
            [tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)],
            dtype=np.int64,
        ) - 1
        if face.Orientation() == TopAbs_REVERSED:
            indices = indices[:, ::-1]

        vertex_blocks.append(nodes)
        triangle_blocks.append(indices + offset)
        offset += len(nodes)

    if not triangle_blocks:
        return TriangleMesh(np.empty((0, 3)), np.empty((0, 3), dtype=np.int64))
    return TriangleMesh(np.vstack(vertex_blocks), np.vstack(triangle_blocks))


# --- helpers -----------------------------------------------------------------
def _unique_count(shape, kind) -> int:
    from OCP.OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher
    from OCP.TopExp import TopExp

    found = IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher()
    TopExp.MapShapes_s(shape, kind, found)
    return found.Size()


def _genus(vertices: int, edges: int, faces: int, wires: int, shells: int) -> int | None:
    """Euler-Poincare: V - E + F - (L - F) = 2(S - G), solved for G.

    L counts every face boundary loop, so a face with an inner loop (a hole
    through a plane) contributes correctly. Returns None if the counts are not
    self-consistent, which signals non-manifold topology rather than a part
    with fractional holes.
    """
    twice = 2 * shells - (vertices - edges + 2 * faces - wires)
    if twice < 0 or twice % 2:
        return None
    return twice // 2
