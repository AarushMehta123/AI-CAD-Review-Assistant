"""Builds the facts sent to the AI provider.

This module is the privacy boundary. It constructs the payload field by field
from an explicit whitelist, rather than filtering a dictionary, so a new
geometry field added later cannot leak by accident - it simply will not appear
until someone adds it here deliberately.

Never included: the CAD file or any part of it, the tessellation, the file
name, the content hash, storage keys, upload or job identifiers, and the
FreeCAD object labels (which are the user's own naming).
"""

from __future__ import annotations

from app.models.domain import AnalysisConfig
from app.services.analysis.dfm.models import Finding
from app.services.costing.materials import get_material


def build_facts(geometry: dict, config: AnalysisConfig, findings: list[Finding]) -> dict:
    """Assemble the measured numbers and rule findings for interpretation."""
    material = get_material(config.material_id)
    return {
        "part": _part(geometry),
        "manufacturing": {
            "process": config.process.value.replace("_", " "),
            "material": material.name if material else "unspecified",
            "material_category": material.category if material else None,
            "quantity": config.quantity,
        },
        "findings": [_finding(f) for f in findings],
    }


def _part(geometry: dict) -> dict:
    size = (geometry.get("bounding_box") or {}).get("size") or {}
    mass = geometry.get("mass") or {}
    wall = geometry.get("wall_thickness") or {}
    topology = geometry.get("topology") or {}
    oriented = geometry.get("oriented_box") or {}
    features = geometry.get("features") or {}
    complexity = geometry.get("complexity") or {}

    part = {
        "source_format": geometry.get("source_format"),
        "representation": geometry.get("representation"),
        "units": "mm",
        "size_mm": {axis: size.get(axis) for axis in ("x", "y", "z")},
        "volume_mm3": mass.get("volume_mm3"),
        "surface_area_mm2": mass.get("surface_area_mm2"),
        # Stock is the tightest block the part fits in - what a machinist buys -
        # and utilisation is measured against that same block, so this figure
        # and the rule's "material removed" always agree. Quoting the
        # axis-aligned box here instead gave the model two different answers
        # for the same question.
        "stock_block_mm": oriented.get("sizes_mm"),
        "stock_utilisation_percent": _percent(mass.get("volume_mm3"), oriented.get("volume_mm3")),
        "is_closed_solid": (geometry.get("integrity") or {}).get("closed"),
    }
    if wall:
        # The ray caster's maximum is the distance straight through the solid
        # along its longest axis, not a wall. Sending it invited the model to
        # talk about a "120 mm wall", so only the thin-side statistics go.
        part["wall_thickness_mm"] = {
            "minimum": wall.get("min_mm"),
            "fifth_percentile": wall.get("p05_mm"),
            "median": wall.get("median_mm"),
            "method": "thickness where the part is thin, sampled by ray casting; "
            "a thinner spot may lie between samples",
        }
    if topology:
        part["faces"] = topology.get("faces")
        # The topological count includes every through opening - slots and
        # cut-outs as well as round holes - while `holes` lists round holes
        # only. Sending it as "through_holes" left the model asking where the
        # extra hole was.
        part["through_openings"] = topology.get("through_holes")
        part["surface_types"] = topology.get("surface_types")
    if features:
        part["round_holes"] = [
            {
                "diameter_mm": hole.get("diameter_mm"),
                "depth_mm": hole.get("depth_mm"),
                "through": hole.get("through"),
            }
            for hole in features.get("holes", [])
        ]
        part["min_internal_corner_radius_mm"] = features.get("min_internal_corner_radius_mm")
    if complexity:
        part["complexity_index_0_100"] = complexity.get("index")
    return part


def _finding(finding: Finding) -> dict:
    out = {
        "id": finding.id,
        "severity": finding.severity.value,
        "title": finding.title,
        "detail": finding.detail,
        "measured": finding.measured.describe(),
    }
    if finding.limit is not None:
        out["limit"] = finding.limit.describe()
    if finding.suggestion:
        out["deterministic_suggestion"] = finding.suggestion
    return out


def _percent(part: float | None, whole: float | None) -> float | None:
    if not part or not whole:
        return None
    return round(100 * part / whole, 1)
