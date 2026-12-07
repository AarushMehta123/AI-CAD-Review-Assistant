"""Supported CAD format registry.

Single source of truth for which extensions the platform accepts and what it
can currently do with them. The frontend reads this via
`GET /api/v1/capabilities`, so the UI can never drift out of sync with the
backend about what is genuinely supported.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CadFormat:
    key: str
    label: str
    extensions: tuple[str, ...]
    kind: str  # "boundary_representation" | "tessellated"
    note: str


SUPPORTED_FORMATS: tuple[CadFormat, ...] = (
    CadFormat(
        key="step",
        label="STEP",
        extensions=(".step", ".stp"),
        kind="boundary_representation",
        note="Preferred format. Carries exact B-Rep solids, so volume, area, "
        "topology and hole counts are computed from the true surfaces.",
    ),
    CadFormat(
        key="iges",
        label="IGES",
        extensions=(".iges", ".igs"),
        kind="boundary_representation",
        note="Surface-based exchange format. Loose surfaces are sewn into a "
        "solid where possible; if they do not close, volume is not reported.",
    ),
    CadFormat(
        key="fcstd",
        label="FreeCAD",
        extensions=(".fcstd",),
        kind="boundary_representation",
        note="FreeCAD project, read directly without FreeCAD installed. Each "
        "Body's finished shape is measured; sketches, datum geometry and "
        "intermediate features are ignored.",
    ),
    CadFormat(
        key="stl",
        label="STL",
        extensions=(".stl",),
        kind="tessellated",
        note="Triangle mesh only, with no unit or feature data. Volume and "
        "thickness are computed from the triangles; hole counts are not available.",
    ),
)

_BY_EXTENSION: dict[str, CadFormat] = {
    ext: fmt for fmt in SUPPORTED_FORMATS for ext in fmt.extensions
}

ACCEPTED_EXTENSIONS: tuple[str, ...] = tuple(sorted(_BY_EXTENSION))


def format_for_extension(extension: str) -> CadFormat | None:
    return _BY_EXTENSION.get(extension.lower())
