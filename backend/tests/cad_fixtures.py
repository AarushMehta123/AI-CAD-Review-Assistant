"""Real CAD files with known, closed-form answers.

Built with the OCCT kernel itself and written through its STEP, IGES and STL
exporters, so the engine is tested on genuine exchange files rather than on
in-memory shapes. Every expected value below is computed by hand, not by the
engine under test.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

# --- Expected values -----------------------------------------------------------
# Plate: 100 x 60 x 20 mm block with one 20 mm diameter through-hole.
PLATE_SIZE = (100.0, 60.0, 20.0)
PLATE_HOLE_RADIUS = 10.0
PLATE_VOLUME = 100 * 60 * 20 - math.pi * PLATE_HOLE_RADIUS**2 * 20
# Block faces, minus the two hole openings, plus the bore wall.
PLATE_AREA = (
    2 * (100 * 60 + 100 * 20 + 60 * 20)
    - 2 * math.pi * PLATE_HOLE_RADIUS**2
    + 2 * math.pi * PLATE_HOLE_RADIUS * 20
)

# Box used for STL: plain 100 x 60 x 20 mm block.
BOX_VOLUME = 100 * 60 * 20
BOX_AREA = 2 * (100 * 60 + 100 * 20 + 60 * 20)

# Hollow: 50 mm cube with a sealed 46 mm internal void -> 2 mm walls.
HOLLOW_WALL = 2.0
HOLLOW_VOLUME = 50**3 - 46**3

# One-inch cube, stored in inches.
INCH_CUBE_VOLUME_MM3 = 25.4**3


def build_all(directory: Path) -> dict[str, Path]:
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.IGESControl import IGESControl_Writer
    from OCP.StlAPI import StlAPI_Writer

    from app.services.cad.occt.loader import silence_occt

    silence_occt()
    directory.mkdir(parents=True, exist_ok=True)
    files: dict[str, Path] = {}

    files["plate_step"] = _write_step(_plate(), directory / "plate.step")
    files["hollow_step"] = _write_step(_hollow(), directory / "hollow.step")
    files["inch_step"] = _inch_cube(directory)

    iges = IGESControl_Writer("MM", 1)
    iges.AddShape(_plate())
    iges.ComputeModel()
    iges.Write(str(directory / "plate.igs"))
    files["plate_iges"] = directory / "plate.igs"

    box = BRepPrimAPI_MakeBox(*PLATE_SIZE).Shape()
    BRepMesh_IncrementalMesh(box, 0.1)
    StlAPI_Writer().Write(box, str(directory / "box.stl"))
    files["box_stl"] = directory / "box.stl"

    files["open_stl"] = _open_stl(files["box_stl"], directory / "open.stl")
    files.update(build_freecad(directory))
    return files


def _plate():
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    block = BRepPrimAPI_MakeBox(*PLATE_SIZE).Shape()
    axis = gp_Ax2(gp_Pnt(50, 30, -1), gp_Dir(0, 0, 1))
    hole = BRepPrimAPI_MakeCylinder(axis, PLATE_HOLE_RADIUS, 22.0).Shape()
    return BRepAlgoAPI_Cut(block, hole).Shape()


def _hollow():
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt

    outer = BRepPrimAPI_MakeBox(50.0, 50.0, 50.0).Shape()
    inner = BRepPrimAPI_MakeBox(gp_Pnt(2, 2, 2), 46.0, 46.0, 46.0).Shape()
    return BRepAlgoAPI_Cut(outer, inner).Shape()


def _write_step(shape, path: Path) -> Path:
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer

    writer = STEPControl_Writer()
    writer.Transfer(shape, STEPControl_AsIs)
    writer.Write(str(path))
    return path


def _inch_cube(directory: Path) -> Path:
    """A 1-unit cube whose file declares its length unit as the inch.

    OCCT's writer ignores unit settings in this version, so the unit entity is
    rewritten to the standard form an inch-based CAD export uses. Read back
    correctly, the cube must measure 25.4 mm per side.
    """
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

    mm_file = _write_step(BRepPrimAPI_MakeBox(1.0, 1.0, 1.0).Shape(), directory / "unit_cube_mm.step")
    text = mm_file.read_text()
    pattern = re.compile(
        r"#(\d+) = \( LENGTH_UNIT\(\) NAMED_UNIT\(\*\) SI_UNIT\(\.MILLI\.,\.METRE\.\) \);"
    )
    match = pattern.search(text)
    assert match, "length unit entity not found in exported STEP"
    inch = (
        f"#{match.group(1)} = ( CONVERSION_BASED_UNIT('INCH',#99001) LENGTH_UNIT() NAMED_UNIT(#99002) );\n"
        "#99001 = LENGTH_MEASURE_WITH_UNIT(LENGTH_MEASURE(25.4),#99003);\n"
        "#99002 = DIMENSIONAL_EXPONENTS(1.,0.,0.,0.,0.,0.,0.);\n"
        "#99003 = ( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) );"
    )
    path = directory / "inch_cube.step"
    path.write_text(pattern.sub(inch, text, count=1))
    return path


def _open_stl(source: Path, path: Path) -> Path:
    """The box STL with one facet deleted: a mesh with a hole in its skin."""
    lines = source.read_text().splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip().startswith("facet"))
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == "endfacet")
    path.write_text("\n".join(lines[:start] + lines[end + 1 :]) + "\n")
    return path


# --- FreeCAD projects ------------------------------------------------------------
# Built to mirror the structure of real FreeCAD 1.x files: Document.xml plus one
# OCCT .brp per shape, with PartDesign features stored cumulatively.

TWO_BODY_VOLUME = BOX_VOLUME + HOLLOW_VOLUME


def build_freecad(directory: Path) -> dict[str, Path]:
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    block = BRepPrimAPI_MakeBox(*PLATE_SIZE).Shape()
    plate = _plate()
    cylinder = BRepPrimAPI_MakeCylinder(
        gp_Ax2(gp_Pnt(50, 30, -1), gp_Dir(0, 0, 1)), PLATE_HOLE_RADIUS, 22.0
    ).Shape()

    files = {}
    # PartDesign: Pad (block) -> Pocket (plate) is the Tip. An empty reference
    # body and a sketch sit alongside, as in a real project.
    files["fcstd_partdesign"] = _fcstd(
        directory / "partdesign.FCStd",
        [
            _obj("RefBody", "PartDesign::Body", "Reference", shape=None, group=["Sketch"]),
            _obj("Sketch", "Sketcher::SketchObject", "Sketch"),
            _obj("Body", "PartDesign::Body", "Bracket", shape=plate, tip="Pocket", group=["Pad", "Pocket"]),
            _obj("Pad", "PartDesign::Pad", "Pad", shape=block, links={"Profile": "Sketch"}),
            _obj("Pocket", "PartDesign::Pocket", "Pocket", shape=plate, links={"BaseFeature": "Pad"}),
        ],
    )
    # Part workbench: Cut(Box, Cylinder). Only the Cut is the part.
    files["fcstd_part_cut"] = _fcstd(
        directory / "part_cut.FCStd",
        [
            _obj("Box", "Part::Box", "Box", shape=block),
            _obj("Cylinder", "Part::Cylinder", "Cylinder", shape=cylinder),
            _obj("Cut", "Part::Cut", "Plate", shape=plate, links={"Base": "Box", "Tool": "Cylinder"}),
        ],
    )
    # Two independent bodies, placed apart so they do not overlap.
    files["fcstd_two_bodies"] = _fcstd(
        directory / "two_bodies.FCStd",
        [
            _obj("Body", "PartDesign::Body", "Block", shape=block, tip="Pad"),
            _obj("Body001", "PartDesign::Body", "Shell", shape=_moved(_hollow(), 200.0), tip="Pocket"),
        ],
    )
    # Nothing solid at all.
    files["fcstd_sketch_only"] = _fcstd(
        directory / "sketch_only.FCStd",
        [
            _obj("Body", "PartDesign::Body", "Empty", shape=None, group=["Sketch"]),
            _obj("Sketch", "Sketcher::SketchObject", "Sketch"),
        ],
    )
    return files


def _obj(name, type_, label, *, shape=None, tip=None, group=(), links=None):
    return {"name": name, "type": type_, "label": label, "shape": shape,
            "tip": tip, "group": list(group), "links": links or {}}


def _fcstd(path: Path, objects: list[dict]) -> Path:
    import zipfile

    from OCP.BRepTools import BRepTools

    declarations, data, shapes = [], [], {}
    for obj in objects:
        declarations.append(f'<Object type="{obj["type"]}" name="{obj["name"]}"/>')
        props = [f'<Property name="Label" type="App::PropertyString"><String value="{obj["label"]}"/></Property>']
        if obj["type"] != "Sketcher::SketchObject":
            entry = f'{obj["name"]}.Shape.brp'
            props.append(f'<Property name="Shape" type="Part::PropertyPartShape"><Part file="{entry}"/></Property>')
            shapes[entry] = obj["shape"]
        if obj["tip"]:
            props.append(f'<Property name="Tip" type="App::PropertyLink"><Link value="{obj["tip"]}"/></Property>')
        if obj["group"]:
            links = "".join(f'<Link value="{m}"/>' for m in obj["group"])
            props.append(f'<Property name="Group" type="App::PropertyLinkList"><LinkList count="{len(obj["group"])}">{links}</LinkList></Property>')
        for prop, target in obj["links"].items():
            props.append(f'<Property name="{prop}" type="App::PropertyLink"><Link value="{target}"/></Property>')
        data.append(f'<Object name="{obj["name"]}"><Properties Count="{len(props)}">{"".join(props)}</Properties></Object>')

    document = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<Document SchemaVersion="4" ProgramVersion="1.1">'
        f'<Objects Count="{len(objects)}">{"".join(declarations)}</Objects>'
        f'<ObjectData Count="{len(objects)}">{"".join(data)}</ObjectData>'
        "</Document>"
    )

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("Document.xml", document)
        for entry, shape in shapes.items():
            if shape is None:
                archive.writestr(entry, b"")  # FreeCAD writes empty shapes as 0 bytes
                continue
            scratch = path.with_name(entry)
            BRepTools.Write_s(shape, str(scratch))
            archive.write(scratch, entry)
            scratch.unlink()
        archive.comment = b"FreeCAD Document"
    return path


def _moved(shape, dx: float):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Trsf, gp_Vec

    move = gp_Trsf()
    move.SetTranslation(gp_Vec(dx, 0, 0))
    return BRepBuilderAPI_Transform(shape, move, True).Shape()
