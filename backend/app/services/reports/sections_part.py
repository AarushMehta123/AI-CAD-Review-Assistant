"""Report sections describing the part: cover, status and geometry."""

from __future__ import annotations

from datetime import datetime, timezone

from reportlab.platypus import Paragraph, Spacer

from app.models.domain import AnalysisJob, Upload
from app.models.enums import TaskStatus
from app.services.cad.mesh import TriangleMesh
from app.services.costing.materials import get_material
from app.services.reports.blocks import (
    boxed,
    data_table,
    dims,
    fmt,
    grams,
    heading,
    key_values,
    money,
    para,
    plain,
    process_label,
)
from app.services.reports.styles import CONTENT_WIDTH, SEVERITY_LABEL, STYLES
from app.services.reports.views import orthographic_views

STATUS_TEXT = {
    TaskStatus.COMPLETED: "Completed",
    TaskStatus.FAILED: "Failed",
    TaskStatus.NOT_IMPLEMENTED: "Not available",
    TaskStatus.PENDING: "Not run",
    TaskStatus.RUNNING: "Not finished",
}


def cover(job: AnalysisJob, upload: Upload | None, results: dict, mesh: TriangleMesh | None) -> list:
    config = job.config
    material = get_material(config.material_id)

    out = [
        Paragraph("Engineering Design Review", STYLES["title"]),
        Spacer(0, 3),
        para(job.name, "subtitle"),
        Spacer(0, 10),
        key_values([
            ("Model file", upload.filename if upload else "Removed after analysis"),
            ("Format", upload.format_label if upload else "-"),
            ("Material", material.name if material else plain(config.material_id)),
            ("Process", process_label(config.process.value)),
            ("Quantity", f"{config.quantity:,}"),
            ("Tolerance / finish", f"{plain(config.tolerance.value)} / {plain(config.finish.value)}"),
            ("Analysis", job.id),
            ("Report generated", datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")),
        ]),
        Spacer(0, 10),
    ]

    if mesh is not None:
        views = orthographic_views(mesh, CONTENT_WIDTH, 175)
        if views is not None:
            out += [views, Spacer(0, 3),
                    para("Orthographic views at a common scale, drawn from the model's own geometry.", "small"),
                    Spacer(0, 8)]

    out += _headline(results, material)
    out += [Spacer(0, 8), *module_status(job)]
    return out


def _headline(results: dict, material) -> list:
    rows: list[tuple[str, object]] = []
    geometry = results.get("geometry")
    if geometry:
        size = geometry["bounding_box"]["size"]
        volume = geometry["mass"]["volume_mm3"]
        rows.append(("Overall size", dims((size["x"], size["y"], size["z"]))))
        if volume and material:
            rows.append(("Mass", f"{fmt(grams(volume, material.density_kg_m3), 'g')} in {material.name}"))

    review = results.get("manufacturability")
    if review:
        counts = review["counts"]
        worst = review.get("worst_severity")
        summary = ", ".join(
            f"{counts[s]} {SEVERITY_LABEL[s].lower()}" for s in ("high", "medium", "low", "info") if counts.get(s)
        )
        rows.append(("Design findings", summary or "None"))
        rows.append(("Most serious", SEVERITY_LABEL[worst] if worst else "No issues found"))

    cost = results.get("cost")
    if cost:
        rows.append(("Estimated cost", f"{money(cost['unit_cost'])} per part "
                     f"({money(cost['unit_cost_low'])} to {money(cost['unit_cost_high'])})"))
        rows.append(("Batch", f"{money(cost['batch_cost'])} for {cost['quantity']:,}"))

    if not rows:
        return [boxed([para("No module produced results for this analysis. See the status table below.")])]
    return [*heading("Summary"), key_values(rows)]


def module_status(job: AnalysisJob) -> list:
    """Every requested module, including those that produced nothing.

    A report that silently omitted a failed module would read as more
    complete than the analysis behind it.
    """
    rows = [
        [task.module.value.replace("_", " ").capitalize(),
         STATUS_TEXT.get(task.status, task.status.value),
         task.message or ("Results below." if task.status is TaskStatus.COMPLETED else "-")]
        for task in job.tasks
    ]
    return [*heading("Analysis modules"), data_table(["Module", "Status", "Notes"], rows, [0.2, 0.16, 0.64])]


def geometry_section(geometry: dict, material) -> list:
    out = heading("Geometry", "Measured by Open CASCADE from the model file")
    box, mass = geometry["bounding_box"], geometry["mass"]
    oriented = geometry.get("oriented_box")
    centroid = mass.get("centroid")
    fill = mass.get("bounding_box_fill_ratio")
    size = box["size"]

    rows = [
        ("Bounding box", dims((size["x"], size["y"], size["z"]))),
        ("Oriented box", dims(oriented["sizes_mm"]) if oriented else "Not computed for meshes"),
        ("Volume", fmt(mass["volume_mm3"], "mm3") if mass.get("volume_mm3") else "Not available: open geometry"),
        ("Surface area", fmt(mass["surface_area_mm2"], "mm2")),
        ("Centroid",
         f"({fmt(centroid['x'])}, {fmt(centroid['y'])}, {fmt(centroid['z'])}) mm" if centroid else "-"),
        ("Fill of bounding box", fmt(fill * 100, "%") if fill else "-"),
    ]
    if oriented and mass.get("volume_mm3") and oriented.get("volume_mm3"):
        # The tighter block is what stock is bought as, and what the design
        # review's "material removed" is measured against; quoting only the
        # axis-aligned fill invites comparing two different boxes.
        rows.append(("Fill of oriented box", fmt(100 * mass["volume_mm3"] / oriented["volume_mm3"], "%")))
    if mass.get("volume_mm3") and material:
        rows.append(("Mass", f"{fmt(grams(mass['volume_mm3'], material.density_kg_m3), 'g')} "
                             f"({material.density_kg_m3:,.0f} kg/m3)"))
    out += [key_values(rows), Spacer(0, 4), para(geometry.get("unit_note", ""), "small")]
    if geometry.get("source_note"):
        out.append(para(geometry["source_note"], "small"))

    out += _walls(geometry.get("wall_thickness"))
    out += _features(geometry.get("topology"), geometry.get("features"))

    integrity = geometry["integrity"]
    if integrity.get("warnings"):
        out += heading("Measurement limits")
        out += [para(f"- {warning}") for warning in integrity["warnings"]]
    engine = geometry["engine"]
    out += [Spacer(0, 6), para(
        f"{engine['kernel']} via {engine['bindings']} {engine['bindings_version']}. "
        f"Closed solid: {'yes' if integrity['closed'] else 'no'}. "
        f"Automatically repaired: {'yes' if integrity['healed'] else 'no'}.", "small")]
    return out


def _walls(wall: dict | None) -> list:
    out = heading("Wall thickness", "Sampled by ray casting - a thinner spot may lie between samples")
    if not wall:
        return out + [para("Not available: wall thickness needs a closed solid or watertight mesh.")]
    return out + [
        key_values([
            ("Minimum", fmt(wall["min_mm"], "mm")),
            ("5th percentile", fmt(wall["p05_mm"], "mm")),
            ("Median", fmt(wall["median_mm"], "mm")),
            ("Samples", f"{wall['samples_resolved']} of {wall['samples_requested']}"),
        ]),
        Spacer(0, 3),
        para(wall["note"], "small"),
    ]


def _features(topology: dict | None, features: dict | None) -> list:
    out = heading("Topology and features", "Counted from the boundary representation")
    if not topology:
        return out + [para("Not available: a mesh file carries no face or feature data.")]

    openings = topology["through_holes"]
    holes = (features or {}).get("holes") or []
    round_through = sum(1 for h in holes if h["through"])
    out.append(key_values([
        ("Faces / edges", f"{topology['faces']} / {topology['edges']}"),
        ("Through openings", openings if openings is not None else "-"),
        ("Round holes", f"{len(holes)} ({round_through} through)"),
        ("Surface types", ", ".join(f"{kind} {n}" for kind, n in topology["surface_types"].items())),
        ("Tightest internal corner",
         fmt(features.get("min_internal_corner_radius_mm"), "mm radius") if features else "-"),
    ]))

    if openings is not None and openings > round_through:
        other = openings - round_through
        out += [Spacer(0, 3), para(
            f"{other} through opening(s) are not round - slots or cut-outs - and are "
            "counted above but not listed in the hole table.", "small")]
    if holes:
        grouped: dict[tuple, int] = {}
        for hole in holes:
            key = (round(hole["diameter_mm"], 3), round(hole["depth_mm"], 3), hole["through"])
            grouped[key] = grouped.get(key, 0) + 1
        rows = [
            [str(n), fmt(d, "mm"), fmt(depth, "mm"), "Through" if through else "Blind", fmt(depth / d, "", 2)]
            for (d, depth, through), n in sorted(grouped.items())
        ]
        out += [Spacer(0, 5), data_table(
            ["Count", "Diameter", "Depth", "Type", "Depth / dia."],
            rows, [0.12, 0.22, 0.22, 0.22, 0.22], numeric=(0, 1, 2, 4),
        )]
    return out
