"""Read FreeCAD projects (.FCStd) without FreeCAD.

An .FCStd file is a ZIP archive: `Document.xml` describes the model tree, and
each object's geometry is stored alongside as an OCCT `.brp` file, which the
kernel reads natively.

The difficulty is choosing *which* shapes make up the part. A project holds
sketches, datum planes, reference bodies and every intermediate feature - and
each PartDesign feature's shape is cumulative (Pad001 contains Pad). Measuring
every solid in the archive would count the same material several times. The
rules below select only finished geometry:

1. A PartDesign Body with a solid shape is a part. Its shape is its Tip - the
   final feature - so intermediate features are never measured separately.
2. Outside Bodies, a Part-workbench object with a solid is a part only if no
   other Part-workbench operation consumes it (a Cut of a Box and a Cylinder
   is one part, not three).
3. Sketches, datum geometry and empty bodies carry no solid and are skipped.

FreeCAD stores all geometry in millimetres.
"""

from __future__ import annotations

import tempfile
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path

from app.core.errors import CadProcessingError
from app.services.cad.occt.loader import LoadedShape, heal

# A single shape entry larger than this is treated as hostile (zip bomb).
_MAX_ENTRY_BYTES = 1024 * 1024 * 1024

_BODY = "PartDesign::Body"
_LINK_TAGS = {"Link", "LinkSub", "LinkList", "LinkSubList", "XLink", "XLinkSub", "XLinkSubList"}
_CONTAINERS = {"App::Part", "App::Link", "App::LinkGroup"}


@dataclass(frozen=True)
class _Object:
    name: str
    type: str
    label: str
    shape_file: str | None
    tip: str | None
    group: tuple[str, ...]
    references: frozenset[str]


def read_fcstd(path: Path) -> LoadedShape:
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound

    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile as exc:
        raise CadProcessingError(
            "The FreeCAD file could not be opened.",
            detail="It is not a valid .FCStd archive. Save the project again from FreeCAD.",
        ) from exc

    with archive, tempfile.TemporaryDirectory() as scratch:
        objects = _parse_document(archive)
        warnings: list[str] = []

        parts = []
        for index, obj in enumerate(_select_parts(objects)):
            shape = _read_shape(archive, obj.shape_file, Path(scratch) / f"{index}.brp")
            if shape is not None and _has_solid(shape):
                parts.append((obj, shape))

    if not parts:
        raise CadProcessingError(
            "The FreeCAD project contains no solid part.",
            detail="Only sketches, datum geometry or empty bodies were found. Make "
            "sure the body has a finished solid feature (for example a Pad) and "
            "save the project again.",
        )

    if len(parts) == 1:
        shape = parts[0][1]
    else:
        builder = BRep_Builder()
        shape = TopoDS_Compound()
        builder.MakeCompound(shape)
        for _, part in parts:
            builder.Add(shape, part)
        names = ", ".join(f"'{obj.label}'" for obj, _ in parts)
        warnings.append(
            f"The project contains {len(parts)} separate parts ({names}); they "
            "are measured together as one model."
        )

    if any(obj.type in _CONTAINERS for obj in objects.values()):
        warnings.append(
            "The project uses App::Part or Link containers. Their placements are "
            "not applied, so parts inside them may sit differently than in FreeCAD."
        )

    loaded = heal(LoadedShape(shape, warnings=warnings))
    loaded.source_note = _describe(parts)
    return loaded


# --- document model ---------------------------------------------------------------
def _parse_document(archive: zipfile.ZipFile) -> dict[str, _Object]:
    if "Document.xml" not in archive.namelist():
        raise CadProcessingError(
            "This archive is not a FreeCAD project.",
            detail="A .FCStd file must contain Document.xml.",
        )
    try:
        root = ET.fromstring(archive.read("Document.xml"))
    except ET.ParseError as exc:
        raise CadProcessingError(
            "The FreeCAD project's model tree is damaged.",
            detail="Document.xml could not be parsed. Save the project again from FreeCAD.",
        ) from exc

    types = {
        o.get("name"): o.get("type", "")
        for o in root.iterfind("Objects/Object")
        if o.get("name")
    }

    objects: dict[str, _Object] = {}
    for data in root.iterfind("ObjectData/Object"):
        name = data.get("name")
        if name not in types:
            continue
        props = {p.get("name"): p for p in data.iterfind("Properties/Property")}
        objects[name] = _Object(
            name=name,
            type=types[name],
            label=_value(props.get("Label")) or name,
            shape_file=_shape_file(props.get("Shape")),
            tip=_value(props.get("Tip")) or None,
            group=tuple(_linked_names(props.get("Group"))),
            references=frozenset(
                ref
                for pname, prop in props.items()
                if pname != "Group"
                for ref in _linked_names(prop)
                if ref != name
            ),
        )
    return objects


def _select_parts(objects: dict[str, _Object]) -> list[_Object]:
    in_a_body = {member for obj in objects.values() if obj.type == _BODY for member in obj.group}

    # Only a Part-workbench operation consumes its inputs. PartDesign references
    # (a SubShapeBinder pointing at another body) copy geometry and leave the
    # original standing.
    consumed = {
        ref for obj in objects.values() if obj.type.startswith("Part::") for ref in obj.references
    }

    chosen = []
    for obj in objects.values():
        if not obj.shape_file or obj.name in consumed:
            continue
        if obj.type == _BODY:
            chosen.append(obj)
        elif obj.type.startswith("Part::") and obj.name not in in_a_body:
            chosen.append(obj)
    return chosen


def _describe(parts) -> str:
    descriptions = []
    for obj, _ in parts:
        if obj.type == _BODY and obj.tip:
            descriptions.append(f"body '{obj.label}' (final feature: {obj.tip})")
        else:
            descriptions.append(f"'{obj.label}' ({obj.type})")
    return "Measured FreeCAD " + "; ".join(descriptions) + "."


# --- XML helpers ----------------------------------------------------------------
def _value(prop: ET.Element | None) -> str:
    child = next(iter(prop), None) if prop is not None else None
    return child.get("value", "") if child is not None else ""


def _shape_file(prop: ET.Element | None) -> str | None:
    child = next(iter(prop), None) if prop is not None else None
    return child.get("file") if child is not None else None


def _linked_names(prop: ET.Element | None):
    """Object names referenced by any FreeCAD link property."""
    if prop is None:
        return
    for element in prop.iter():
        if element.tag in _LINK_TAGS:
            for attribute in ("value", "obj", "name"):
                target = element.get(attribute)
                if target:
                    yield target


# --- geometry -------------------------------------------------------------------
def _read_shape(archive: zipfile.ZipFile, entry: str | None, target: Path):
    from OCP.BRep import BRep_Builder
    from OCP.BRepTools import BRepTools
    from OCP.TopoDS import TopoDS_Shape

    if not entry or entry not in archive.namelist():
        return None
    info = archive.getinfo(entry)
    if info.file_size == 0:
        return None  # e.g. an empty reference body
    if info.file_size > _MAX_ENTRY_BYTES:
        raise CadProcessingError(
            "The FreeCAD project contains an implausibly large shape.",
            detail=f"'{entry}' expands to more than 1 GB and was not read.",
        )

    # Written under a name we choose: entry names come from the uploaded file
    # and must never decide a path on the server.
    target.write_bytes(archive.read(entry))
    shape = TopoDS_Shape()
    if not BRepTools.Read_s(shape, str(target), BRep_Builder()) or shape.IsNull():
        return None
    return shape


def _has_solid(shape) -> bool:
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer

    return TopExp_Explorer(shape, TopAbs_SOLID).More()
