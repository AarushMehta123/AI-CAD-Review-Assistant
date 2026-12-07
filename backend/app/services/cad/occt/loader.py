"""Read CAD files into OCCT shapes or triangle meshes.

Each reader either returns geometry or raises `CadProcessingError` with a
message aimed at the person who exported the file. Readers never return a
partial or empty result as if it were a model.

Units: STEP and IGES files declare their own length unit, and OCCT converts
on import to its session unit, millimetres. STL has no unit field at all, so
STL coordinates are taken as millimetres and the report says so.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from app.core.errors import CadProcessingError
from app.services.cad.mesh import TriangleMesh


@dataclass
class LoadedShape:
    shape: object  # OCP.TopoDS.TopoDS_Shape
    healed: bool = False
    warnings: list[str] = field(default_factory=list)
    # What was measured, when the file held more than just the part.
    source_note: str | None = None


def silence_occt() -> None:
    """Stop OCCT printing transfer statistics to the server's stdout.

    Its readers and writers log through a global messenger; left alone they
    fill the API log with banner text on every upload.
    """
    from OCP.Message import Message

    messenger = Message.DefaultMessenger_s()
    printers = messenger.Printers()
    while printers.Size() > 0:
        messenger.RemovePrinter(printers.First())
        printers = messenger.Printers()


def read_step(path: Path) -> LoadedShape:
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader

    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone:
        raise CadProcessingError(
            "The STEP file could not be read.",
            detail="The file is not valid ISO 10303-21 data, or it is damaged. "
            "Re-export it from the CAD application.",
        )
    if reader.TransferRoots() == 0:
        raise CadProcessingError(
            "The STEP file contains no transferable geometry.",
            detail="It parsed, but held no shapes - for example only "
            "annotations or an empty assembly structure.",
        )
    return heal(LoadedShape(reader.OneShape()))


def read_iges(path: Path) -> LoadedShape:
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.IGESControl import IGESControl_Reader

    reader = IGESControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone:
        raise CadProcessingError(
            "The IGES file could not be read.",
            detail="The file is not valid IGES data, or it is damaged.",
        )
    if reader.TransferRoots() == 0:
        raise CadProcessingError(
            "The IGES file contains no transferable geometry.",
        )
    loaded = heal(LoadedShape(reader.OneShape()))
    # IGES commonly carries loose trimmed surfaces rather than a solid. Try to
    # sew them into one; if that fails the part is reported as open.
    return _close_surfaces(loaded)


def read_stl(path: Path) -> TriangleMesh:
    from OCP.RWStl import RWStl

    triangulation = RWStl.ReadFile_s(str(path))
    if triangulation is None or triangulation.NbTriangles() == 0:
        raise CadProcessingError(
            "The STL file could not be read or contains no triangles.",
            detail="Check that it is a valid ASCII or binary STL export.",
        )

    nodes = np.empty((triangulation.NbNodes(), 3))
    for i in range(1, triangulation.NbNodes() + 1):
        p = triangulation.Node(i)
        nodes[i - 1] = (p.X(), p.Y(), p.Z())

    tris = np.empty((triangulation.NbTriangles(), 3), dtype=np.int64)
    for i in range(1, triangulation.NbTriangles() + 1):
        tris[i - 1] = triangulation.Triangle(i).Get()

    return TriangleMesh(nodes, tris - 1)


# --- repair ----------------------------------------------------------------
def heal(loaded: LoadedShape) -> LoadedShape:
    """Run OCCT's shape fixer only if the shape fails validation.

    Healing a valid shape can still perturb it, so a clean import is left
    exactly as the CAD system wrote it.
    """
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.ShapeFix import ShapeFix_Shape

    if loaded.shape.IsNull():
        raise CadProcessingError("The file produced an empty shape.")

    if BRepCheck_Analyzer(loaded.shape).IsValid():
        return loaded

    fixer = ShapeFix_Shape(loaded.shape)
    fixer.Perform()
    loaded.shape = fixer.Shape()
    loaded.healed = True
    loaded.warnings.append(
        "The geometry failed OCCT validity checks and was repaired "
        "automatically. Measurements refer to the repaired shape."
    )
    return loaded


def _close_surfaces(loaded: LoadedShape) -> LoadedShape:
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    from OCP.ShapeFix import ShapeFix_Solid
    from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    if TopExp_Explorer(loaded.shape, TopAbs_SOLID).More():
        return loaded

    sewing = BRepBuilderAPI_Sewing(1e-3)
    sewing.Add(loaded.shape)
    sewing.Perform()
    sewn = sewing.SewedShape()

    shells = TopExp_Explorer(sewn, TopAbs_SHELL)
    if not shells.More():
        return loaded

    solid = ShapeFix_Solid().SolidFromShell(TopoDS.Shell(shells.Current()))
    if solid.IsNull():
        return loaded

    loaded.shape = solid
    loaded.healed = True
    loaded.warnings.append(
        "The file contained surfaces rather than a solid; they were sewn "
        "into a closed solid so volume could be computed."
    )
    return loaded
