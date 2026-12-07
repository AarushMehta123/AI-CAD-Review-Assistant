"""Build the Goal 7 reference parts in FreeCAD.

Run with FreeCAD's own command-line interpreter, not the backend's Python:

    "C:\\Program Files\\FreeCAD 1.1\\bin\\freecadcmd.exe" validation\\build_parts.py

Every part is a simple solid whose answers can be worked out by hand (see
cases.py). Each is saved twice: as a FreeCAD document (.FCStd), so it can be
opened and inspected in FreeCAD, and as a STEP export, which is what the
validation uploads. FreeCAD's own volume and area are written to
parts/freecad_measurements.json as a second opinion beside the hand
calculation.

Coordinates: millimetres, the box's minimum corner at the origin, Z up.
"""

import json
import os

import FreeCAD
import Part
from FreeCAD import Vector as V

HERE = os.environ.get("AIEDA_VALIDATION_DIR") or os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "parts")


# --- building blocks ---------------------------------------------------------------
def box(x, y, z, at=(0, 0, 0)):
    return Part.makeBox(x, y, z, V(*at))


def bore(diameter, depth, at, direction=(0, 0, 1)):
    """A cylinder used as a cutting tool, starting at `at` along `direction`."""
    return Part.makeCylinder(diameter / 2, depth, V(*at), V(*direction))


def vertical_edges(shape):
    return [
        e for e in shape.Edges
        if len(e.Vertexes) == 2 and abs(e.Vertexes[0].X - e.Vertexes[1].X) < 1e-9
        and abs(e.Vertexes[0].Y - e.Vertexes[1].Y) < 1e-9
    ]


def pocket_tool(width, length, depth, at, corner_radius):
    """A rectangular pocket cutter; rounded vertical corners if radius > 0."""
    tool = box(width, length, depth, at)
    if corner_radius > 0:
        tool = tool.makeFillet(corner_radius, vertical_edges(tool))
    return tool


def open_box(x, y, z, wall):
    """Open-topped box: walls and floor all `wall` thick."""
    return box(x, y, z).cut(box(x - 2 * wall, y - 2 * wall, z - wall, (wall, wall, wall)))


def clean(shape):
    shape = shape.removeSplitter()
    if not shape.isValid():
        shape.fix(1e-7, 1e-7, 1e-7)
    return shape


# --- the reference parts -------------------------------------------------------------
def plate_hole():
    return box(100, 50, 10).cut(bore(10, 10, (50, 25, 0)))


def l_bracket():
    shape = box(80, 40, 6).fuse(box(6, 40, 60)).removeSplitter()
    inner = [
        e for e in shape.Edges
        if len(e.Vertexes) == 2
        and all(abs(v.X - 6) < 1e-6 and abs(v.Z - 6) < 1e-6 for v in e.Vertexes)
    ]
    shape = shape.makeFillet(5, inner)
    for x in (35, 65):
        shape = shape.cut(bore(6.5, 6, (x, 20, 0)))
    for z in (30, 50):
        shape = shape.cut(bore(6.5, 6, (0, 20, z), (1, 0, 0)))
    return shape


def deep_hole_block():
    return box(40, 40, 60).cut(bore(4, 44, (20, 20, 60 - 44)))


def small_holes_plate():
    shape = box(50, 40, 3)
    for x in (10, 20, 30, 40):
        shape = shape.cut(bore(0.8, 3, (x, 20, 0)))
    return shape


def thin_wall_box():
    return open_box(60, 40, 30, 0.6)


def box_2mm():
    return open_box(60, 40, 30, 2.0)


def solid_block():
    return box(60, 40, 20)


def pocket(radius):
    def build():
        return box(80, 60, 25).cut(pocket_tool(40, 30, 15, (20, 15, 10), radius))
    return build


def sealed_void():
    return box(50, 50, 50).cut(box(20, 20, 20, (15, 15, 15)))


def blind_floor_2mm():
    return box(60, 40, 20).cut(bore(10, 18, (30, 20, 2)))


def thin_floor():
    return box(60, 40, 20).cut(bore(30, 19.5, (30, 20, 0.5)))


def long_beam():
    return box(600, 80, 60)


def laser_plate():
    shape = box(200, 100, 2)
    for x, y in ((15, 15), (185, 15), (15, 85), (185, 85)):
        shape = shape.cut(bore(8, 2, (x, y, 0)))
    return shape


def laser_block():
    return box(50, 50, 30)


PARTS = {
    "plate_hole": plate_hole,
    "l_bracket": l_bracket,
    "deep_hole_block": deep_hole_block,
    "small_holes_plate": small_holes_plate,
    "thin_wall_box": thin_wall_box,
    "box_2mm": box_2mm,
    "solid_block": solid_block,
    "pocket_r0_5": pocket(0.5),
    "pocket_r2": pocket(2.0),
    "pocket_r6": pocket(6.0),
    "pocket_sharp": pocket(0.0),
    "sealed_void": sealed_void,
    "blind_floor_2mm": blind_floor_2mm,
    "thin_floor": thin_floor,
    "long_beam": long_beam,
    "laser_plate": laser_plate,
    "laser_block": laser_block,
}


def main():
    os.makedirs(OUT, exist_ok=True)
    measured = {}
    for name, build in PARTS.items():
        shape = clean(build())
        doc = FreeCAD.newDocument(name)
        obj = doc.addObject("Part::Feature", name)
        obj.Shape = shape
        doc.recompute()
        doc.saveAs(os.path.join(OUT, name + ".FCStd"))
        shape.exportStep(os.path.join(OUT, name + ".step"))
        FreeCAD.closeDocument(doc.Name)

        bb = shape.BoundBox
        measured[name] = {
            "volume_mm3": round(shape.Volume, 4),
            "area_mm2": round(shape.Area, 4),
            "size_mm": [round(bb.XLength, 4), round(bb.YLength, 4), round(bb.ZLength, 4)],
            "solids": len(shape.Solids),
            "shells": len(shape.Shells),
            "valid": shape.isValid(),
        }
        print(f"{name:20s} V={shape.Volume:12.3f}  A={shape.Area:11.3f}  shells={len(shape.Shells)}  valid={shape.isValid()}")

    with open(os.path.join(OUT, "freecad_measurements.json"), "w") as f:
        json.dump({"freecad_version": ".".join(FreeCAD.Version()[:3]), "parts": measured}, f, indent=2)
    print("wrote", len(PARTS), "parts to", OUT)


main()
