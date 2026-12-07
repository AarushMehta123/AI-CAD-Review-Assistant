"""Check what an uploaded file actually contains, regardless of its name.

A file extension is only a claim. The most common way to upload the wrong
thing is saving a CAD tool's *native* project under a `.step` name (FreeCAD's
Save As does exactly this), which then fails much later with an unhelpful
parser error. Checking the content at upload lets the user hear, immediately,
what the file really is and how to export the right one.

The rule throughout: reject only when certain. A file that is merely unusual
is passed on for OCCT to judge, because refusing a legitimate export would be
worse than failing late.
"""

from __future__ import annotations

import struct
import zipfile
from dataclasses import dataclass
from pathlib import Path

_ZIP = b"PK\x03\x04"
_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_PDF = b"%PDF"
_UTF8_BOM = b"\xef\xbb\xbf"

_EXPORT_HINT = "Open it in its CAD application and use Export (not Save As) to write a {label} file."


@dataclass(frozen=True)
class ContentMismatch:
    message: str
    detail: str


def check_content(path: Path, format_key: str, label: str) -> ContentMismatch | None:
    """Return why `path` is not a `label` file, or None if it plausibly is."""
    size = path.stat().st_size
    with path.open("rb") as fh:
        head = fh.read(4096)

    if format_key == "fcstd":
        return _check_fcstd(path, head, label)

    impostor = _identify_other_format(path, head, label)
    if impostor:
        return impostor

    check = {"step": _looks_like_step, "iges": _looks_like_iges, "stl": _looks_like_stl}[format_key]
    if check(head, size):
        return None
    return ContentMismatch(
        message=f"This file does not contain {label} data.",
        detail=_FORMAT_EXPECTATION[format_key] + " " + _EXPORT_HINT.format(label=label),
    )


# --- files that are something else entirely ------------------------------------
def _identify_other_format(path: Path, head: bytes, label: str) -> ContentMismatch | None:
    if head.startswith(_ZIP):
        return _identify_zip(path, label)
    if head.startswith(_OLE):
        return ContentMismatch(
            message=f"This is a native CAD file, not a {label} file.",
            detail="It uses the container format of SolidWorks, Inventor and similar "
            "programs. " + _EXPORT_HINT.format(label=label),
        )
    if head.startswith(_PDF):
        return ContentMismatch(
            message=f"This is a PDF document, not a {label} file.",
            detail="Drawings and PDF exports carry no 3D geometry. "
            + _EXPORT_HINT.format(label=label),
        )
    return None


def _identify_zip(path: Path, label: str) -> ContentMismatch:
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
    except zipfile.BadZipFile:
        names = set()

    if "Document.xml" in names:
        return ContentMismatch(
            message=f"This is a FreeCAD project (.FCStd), not a {label} file.",
            detail="FreeCAD's File > Save As always writes its own project format, "
            "whatever name you type. The assistant reads FreeCAD projects directly: "
            "rename the file to end in .FCStd and upload it again. Alternatively, "
            f"select the Body in FreeCAD and use File > Export to write a real {label} file.",
        )
    if "3D/3dmodel.model" in names:
        return ContentMismatch(
            message=f"This is a 3MF print file, not a {label} file.",
            detail="Export the model as STEP or STL from the program that made it.",
        )
    return ContentMismatch(
        message=f"This is a compressed ZIP archive, not a {label} file.",
        detail="Native project files such as Fusion 360 .f3d are ZIP archives. "
        "If the model is zipped, extract it first; otherwise export it as "
        f"{label} from its CAD application.",
    )


def _check_fcstd(path: Path, head: bytes, label: str) -> ContentMismatch | None:
    """A FreeCAD project is a ZIP archive containing Document.xml."""
    if head.startswith(_ZIP):
        try:
            with zipfile.ZipFile(path) as archive:
                if "Document.xml" in archive.namelist():
                    return None
        except zipfile.BadZipFile:
            pass
        return ContentMismatch(
            message="This archive is not a FreeCAD project.",
            detail="A .FCStd file is a ZIP archive containing Document.xml, which "
            "this one lacks. Save the project again from FreeCAD.",
        )
    other = _identify_other_format(path, head, label)
    return other or ContentMismatch(
        message="This file does not contain FreeCAD data.",
        detail="A .FCStd file is a ZIP archive written by FreeCAD's File > Save.",
    )


# --- does the content match the claimed format? --------------------------------
_FORMAT_EXPECTATION = {
    "step": "A STEP file is text beginning with 'ISO-10303-21'.",
    "iges": "An IGES file is 80-column text with a section letter in column 73.",
    "stl": "An STL file is either text beginning with 'solid' or binary triangle data.",
}


def _looks_like_step(head: bytes, size: int) -> bool:  # noqa: ARG001
    return head.removeprefix(_UTF8_BOM).lstrip().startswith(b"ISO-10303-21")


def _looks_like_iges(head: bytes, size: int) -> bool:  # noqa: ARG001
    """Fixed-format IGES: column 73 of a record holds S, G, D, P or T."""
    lines = head.removeprefix(_UTF8_BOM).splitlines()[:5]
    return any(len(line) >= 73 and line[72:73] in (b"S", b"G", b"D", b"P") for line in lines)


def _looks_like_stl(head: bytes, size: int) -> bool:
    # Binary STL: 80-byte header, uint32 triangle count, 50 bytes per triangle.
    # Checked first, because some binary headers also start with "solid".
    if size >= 84 and len(head) >= 84:
        (count,) = struct.unpack_from("<I", head, 80)
        if size == 84 + 50 * count:
            return True
    return head.removeprefix(_UTF8_BOM).lstrip().lower().startswith(b"solid")
