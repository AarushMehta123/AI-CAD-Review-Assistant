"""Design-for-manufacturing rules.

Every rule is deterministic: it reads measured geometry, compares it with a
published process limit, and states both. No rule guesses, and none of them
calls a language model - the AI layer only explains what these produce.

Rules are written defensively because geometry can be partial: a mesh has no
features, an open shape has no wall thickness. A rule with nothing to measure
returns nothing rather than assuming a value.
"""

from __future__ import annotations

from app.models.domain import AnalysisConfig
from app.models.enums import ManufacturingProcess as Process
from app.services.analysis.dfm.limits import EDM_FLOOR_MM, LIMITS, ProcessLimits
from app.services.analysis.dfm.models import Finding, Location, Measurement, Severity, sort_findings
from app.services.costing.materials import CUSTOM_MATERIAL_ID, get_material

GUIDELINE = "Nominal process guideline; confirm with your supplier."


def evaluate(geometry: dict, config: AnalysisConfig) -> list[Finding]:
    """Run every applicable rule against one model."""
    limits = LIMITS.get(config.process)
    findings: list[Finding] = []

    findings += _source_limits(geometry)
    if limits is None:
        findings.append(
            Finding(
                id="process_not_modelled",
                severity=Severity.INFO,
                title="No rule set for this process",
                detail="'Other' has no published limits in the catalogue, so only "
                "general geometry observations are reported.",
                measured=Measurement(name="Process", text=config.process.value),
                basis="Rule catalogue coverage.",
            )
        )
        return sort_findings(findings)

    findings += _material_fit(config, limits)
    findings += _size(geometry, limits)
    findings += _walls(geometry, config, limits)
    findings += _holes(geometry, config, limits)
    findings += _corners(geometry, config, limits)
    findings += _shape_efficiency(geometry, config)
    findings += _sheet_suitability(geometry, config)
    findings += _enclosed_void(geometry, config, limits)
    findings += _quantity_fit(config)
    return sort_findings(findings)


# --- inputs the analysis could not see -----------------------------------------
def _source_limits(geometry: dict) -> list[Finding]:
    out: list[Finding] = []
    if geometry.get("representation") == "mesh":
        out.append(
            Finding(
                id="mesh_source",
                severity=Severity.INFO,
                title="Mesh file: feature checks unavailable",
                detail="An STL carries triangles only, so hole sizes and corner radii "
                "cannot be measured. Wall and size checks still apply. Upload STEP "
                "or a FreeCAD project for the full review.",
                measured=Measurement(name="Source", text="triangle mesh"),
                basis="Format capability.",
            )
        )
    if geometry.get("integrity", {}).get("closed") is False:
        out.append(
            Finding(
                id="not_closed",
                severity=Severity.MEDIUM,
                title="Model is not a closed solid",
                detail="Volume, wall thickness and internal features cannot be measured "
                "on open geometry, so most manufacturability checks were skipped.",
                measured=Measurement(name="Closed solid", text="no"),
                suggestion="Export the part as a solid body rather than surfaces.",
                basis="Geometry integrity check.",
            )
        )
    return out


def _material_fit(config: AnalysisConfig, limits: ProcessLimits) -> list[Finding]:
    if config.material_id == CUSTOM_MATERIAL_ID:
        return [
            Finding(
                id="custom_material",
                severity=Severity.INFO,
                title="Custom material: material checks skipped",
                detail="Material-dependent rules need catalogue properties. Pick a "
                "catalogue material, or treat material advice as unchecked.",
                measured=Measurement(name="Material", text="custom"),
                basis="Material catalogue coverage.",
            )
        ]

    material = get_material(config.material_id)
    if material is None or material.category not in limits.excluded_material_categories:
        return []
    return [
        Finding(
            id="material_process_mismatch",
            severity=Severity.HIGH,
            title=f"{material.name} cannot be made by {limits.label}",
            detail=f"{limits.label} does not process {material.category.lower()}s. "
            "The chosen material and process are incompatible.",
            measured=Measurement(name="Material", text=f"{material.name} ({material.category})"),
            limit=Measurement(name="Process", text=limits.label),
            suggestion="Choose a compatible material, or change the process "
            "(metals: CNC machining or metal additive).",
            basis="Process capability.",
        )
    ]


def _size(geometry: dict, limits: ProcessLimits) -> list[Finding]:
    sizes = _part_sizes(geometry)
    if not sizes:
        return []
    envelope = sorted(limits.envelope_mm, reverse=True)
    over = [(part, cap) for part, cap in zip(sizes, envelope) if part > cap]
    if over:
        return [
            Finding(
                id="exceeds_envelope",
                severity=Severity.HIGH,
                title=f"Part is larger than a typical {limits.label} envelope",
                detail=f"The part measures {_dims(sizes)}, against a typical working "
                f"envelope of {_dims(envelope)}.",
                measured=Measurement(name="Largest dimension", value=round(sizes[0], 3), unit="mm"),
                limit=Measurement(name="Envelope", value=envelope[0], unit="mm"),
                suggestion="Split the part, or use a larger machine.",
                basis=GUIDELINE,
            )
        ]
    if sizes[0] > 0.9 * envelope[0]:
        return [
            Finding(
                id="near_envelope",
                severity=Severity.LOW,
                title="Part nearly fills the machine envelope",
                detail=f"The largest dimension is {sizes[0]:.1f} mm against a typical "
                f"{envelope[0]:.0f} mm envelope, leaving little room for fixturing.",
                measured=Measurement(name="Largest dimension", value=round(sizes[0], 3), unit="mm"),
                limit=Measurement(name="Envelope", value=envelope[0], unit="mm"),
                basis=GUIDELINE,
            )
        ]
    return []


def _walls(geometry: dict, config: AnalysisConfig, limits: ProcessLimits) -> list[Finding]:
    wall = geometry.get("wall_thickness")
    if not wall:
        return []

    out: list[Finding] = []
    # The 5th percentile represents the part's thin regions without being thrown
    # off by a single unlucky sample, which the raw minimum can be.
    thin, minimum = wall["p05_mm"], wall["min_mm"]
    if thin < limits.min_wall_mm:
        out.append(
            Finding(
                id="thin_wall",
                severity=Severity.HIGH,
                title="Walls are thinner than the process can hold",
                detail=f"Much of the part is thin: the 5th percentile wall is "
                f"{thin:.2f} mm against a {limits.min_wall_mm} mm limit for {limits.label}.",
                measured=Measurement(name="Wall (5th percentile)", value=round(thin, 3), unit="mm"),
                limit=Measurement(name="Minimum wall", value=limits.min_wall_mm, unit="mm"),
                suggestion=f"Thicken thin regions to at least {limits.min_wall_mm} mm.",
                basis=GUIDELINE,
                locations=_thin_locations(wall, limits.min_wall_mm),
            )
        )
    elif minimum < limits.min_wall_mm:
        out.append(
            Finding(
                id="local_thin_wall",
                severity=Severity.MEDIUM,
                title="A local region is thinner than the process limit",
                detail=f"The thinnest sampled point is {minimum:.2f} mm, below the "
                f"{limits.min_wall_mm} mm limit, though most of the part is thicker.",
                measured=Measurement(name="Thinnest sample", value=round(minimum, 3), unit="mm"),
                limit=Measurement(name="Minimum wall", value=limits.min_wall_mm, unit="mm"),
                suggestion="Check the thinnest feature; thickness is sampled, so a "
                "thinner spot may lie between samples.",
                basis=GUIDELINE,
                locations=_thin_locations(wall, limits.min_wall_mm),
            )
        )

    if config.process is Process.INJECTION_MOLDING:
        out += _moulded_walls(wall, limits)
    return out


def _moulded_walls(wall: dict, limits: ProcessLimits) -> list[Finding]:
    """Moulding is governed by wall thickness: it sets cooling time and shrinkage."""
    out: list[Finding] = []
    median, thin = wall["median_mm"], wall["p05_mm"]

    if median > 4.0:
        out.append(
            Finding(
                id="thick_wall_moulding",
                severity=Severity.MEDIUM,
                title="Walls are thick for moulding",
                detail=f"A {median:.2f} mm typical wall cools slowly and tends to sink. "
                "Cooling time rises roughly with the square of wall thickness.",
                measured=Measurement(name="Median wall", value=round(median, 3), unit="mm"),
                limit=Measurement(name="Recommended maximum", value=4.0, unit="mm"),
                suggestion="Core out thick sections to a uniform 2-3 mm wall with ribs.",
                basis=GUIDELINE,
            )
        )

    variation = median / thin if thin > 0 else None
    if variation and limits.max_wall_variation and variation > limits.max_wall_variation:
        out.append(
            Finding(
                id="uneven_wall_moulding",
                severity=Severity.MEDIUM,
                title="Wall thickness is uneven",
                detail=f"Typical wall {median:.2f} mm against {thin:.2f} mm in thin "
                f"regions (ratio {variation:.1f}). Uneven walls cool at different rates "
                "and warp.",
                measured=Measurement(name="Median / thin ratio", value=round(variation, 2)),
                limit=Measurement(name="Recommended maximum", value=limits.max_wall_variation),
                suggestion="Even out wall thickness and blend transitions gradually.",
                basis=GUIDELINE,
            )
        )
    return out


def _holes(geometry: dict, config: AnalysisConfig, limits: ProcessLimits) -> list[Finding]:
    features = geometry.get("features")
    if not features or not features.get("holes"):
        return []

    out: list[Finding] = []
    smallest = features["smallest_hole_diameter_mm"]
    if smallest is not None and smallest < limits.min_hole_diameter_mm:
        out.append(
            Finding(
                id="small_hole",
                severity=Severity.HIGH if smallest < EDM_FLOOR_MM else Severity.MEDIUM,
                title="Holes are smaller than the process makes easily",
                detail=f"The smallest hole is {smallest:.2f} mm across, below the "
                f"{limits.min_hole_diameter_mm} mm practical minimum for {limits.label}.",
                measured=Measurement(name="Smallest hole", value=round(smallest, 3), unit="mm"),
                limit=Measurement(
                    name="Minimum diameter", value=limits.min_hole_diameter_mm, unit="mm"
                ),
                suggestion=f"Enlarge to at least {limits.min_hole_diameter_mm} mm, or cut "
                "the small holes by EDM or laser as a secondary operation.",
                basis=GUIDELINE,
                locations=_hole_locations(
                    [h for h in features["holes"] if h["diameter_mm"] < limits.min_hole_diameter_mm]
                ),
            )
        )

    deepest = features["deepest_hole_ratio"]
    if deepest is not None and deepest > limits.max_hole_depth_ratio:
        out.append(
            Finding(
                id="deep_hole",
                severity=Severity.MEDIUM,
                title="A hole is deep for its diameter",
                detail=f"The deepest hole is {deepest:.1f} times its own diameter, above "
                f"the {limits.max_hole_depth_ratio:g}:1 guideline for {limits.label}.",
                measured=Measurement(name="Depth / diameter", value=round(deepest, 2)),
                limit=Measurement(name="Guideline ratio", value=limits.max_hole_depth_ratio),
                suggestion="Drill from both sides, enlarge the hole, or expect peck "
                "drilling and a longer cycle.",
                basis=GUIDELINE,
                locations=_hole_locations([
                    h for h in features["holes"]
                    if h["diameter_mm"] > 0 and h["depth_mm"] / h["diameter_mm"] > limits.max_hole_depth_ratio
                ]),
            )
        )

    blind = [h for h in features["holes"] if not h["through"]]
    if blind and config.process is Process.SLS_3D_PRINTING:
        out.append(
            Finding(
                id="blind_holes_powder",
                severity=Severity.LOW,
                title="Blind holes trap powder",
                detail=f"{len(blind)} blind hole(s) will hold unsintered powder that has "
                "to be removed after the build.",
                measured=Measurement(name="Blind holes", value=len(blind)),
                suggestion="Add an escape hole, or allow for manual powder removal.",
                basis="Powder-bed process behaviour.",
                locations=_hole_locations(blind),
            )
        )
    return out


def _corners(geometry: dict, config: AnalysisConfig, limits: ProcessLimits) -> list[Finding]:
    if limits.min_internal_corner_radius_mm is None:
        return []
    radius = (geometry.get("features") or {}).get("min_internal_corner_radius_mm")
    if radius is None or radius >= limits.min_internal_corner_radius_mm:
        return []
    return [
        Finding(
            id="tight_internal_corner",
            severity=Severity.MEDIUM,
            title="Internal corners are tight for a cutter",
            detail=f"The tightest internal corner is {radius:.2f} mm radius, so the cutter "
            f"can be no larger than {2 * radius:.2f} mm in diameter. Small cutters are "
            "slow and deflect.",
            measured=Measurement(name="Internal corner radius", value=round(radius, 3), unit="mm"),
            limit=Measurement(
                name="Practical minimum", value=limits.min_internal_corner_radius_mm, unit="mm"
            ),
            suggestion="Increase internal corner radii wherever the design allows.",
            basis=GUIDELINE,
            locations=[
                Location(**c["point"], label=f"{c['radius_mm']:.2f} mm corner radius", size_mm=c["radius_mm"] * 2)
                for c in (geometry.get("features") or {}).get("internal_corners", [])
                if c["radius_mm"] < limits.min_internal_corner_radius_mm
            ],
        )
    ]


def _shape_efficiency(geometry: dict, config: AnalysisConfig) -> list[Finding]:
    out: list[Finding] = []
    mass = geometry.get("mass") or {}
    oriented = geometry.get("oriented_box") or {}
    volume, stock = mass.get("volume_mm3"), oriented.get("volume_mm3")

    if config.process is Process.CNC_MACHINING and volume and stock:
        removed = 1 - volume / stock
        if removed > 0.8:
            out.append(
                Finding(
                    id="high_material_removal",
                    severity=Severity.MEDIUM,
                    title="Most of the stock is machined away",
                    detail=f"The part occupies {100 * volume / stock:.0f}% of its stock "
                    f"block, so about {100 * removed:.0f}% is cut away. That is paid-for "
                    "material and machine time.",
                    measured=Measurement(name="Material removed", value=round(100 * removed, 1), unit="%"),
                    limit=Measurement(name="Review threshold", value=80.0, unit="%"),
                    suggestion="Consider near-net stock, casting or fabrication, or "
                    "relax features that force a large block.",
                    basis="Cost review threshold.",
                )
            )

    sizes = _part_sizes(geometry)
    # Sheet is thin by definition: flagging a laser-cut plate as slender would
    # fault it for being exactly what the process needs.
    if sizes and sizes[2] > 0 and config.process is not Process.SHEET_LASER_CUTTING:
        slenderness = sizes[0] / sizes[2]
        if slenderness > 20:
            out.append(
                Finding(
                    id="slender_part",
                    severity=Severity.MEDIUM,
                    title="Part is long and thin",
                    detail=f"Longest dimension is {slenderness:.0f} times the smallest "
                    f"({_dims(sizes)}). Slender parts chatter when machined and warp "
                    "when printed or moulded.",
                    measured=Measurement(name="Length / thickness", value=round(slenderness, 1)),
                    limit=Measurement(name="Review threshold", value=20.0),
                    suggestion="Expect extra fixturing or support; add stiffening ribs "
                    "if the design allows.",
                    basis="Cost review threshold.",
                )
            )
    return out


def _sheet_suitability(geometry: dict, config: AnalysisConfig) -> list[Finding]:
    """Laser cutting needs a flat plate of constant thickness."""
    if config.process is not Process.SHEET_LASER_CUTTING:
        return []

    sizes = _part_sizes(geometry)
    wall = geometry.get("wall_thickness")
    topology = geometry.get("topology") or {}
    if not sizes or not wall:
        return []

    thickness = sizes[2]
    uniform = abs(wall["median_mm"] - thickness) <= 0.2 * max(thickness, 1e-6)
    mostly_flat = topology.get("planar_face_fraction", 0) >= 0.6 or not topology
    # A plate is thin compared with its face, not merely of even thickness:
    # a solid block has a uniform "wall" too.
    plate_like = thickness <= 0.2 * sizes[1]
    if uniform and mostly_flat and plate_like:
        return []
    return [
        Finding(
            id="not_sheet_like",
            severity=Severity.HIGH,
            title="Part is not a flat sheet",
            detail=f"Laser cutting produces flat profiles of constant thickness. This "
            f"part measures {_dims(sizes)} with a {wall['median_mm']:.2f} mm typical "
            "wall, which does not match a plate of its smallest dimension.",
            measured=Measurement(name="Smallest dimension", value=round(thickness, 3), unit="mm"),
            limit=Measurement(name="Typical wall", value=round(wall["median_mm"], 3), unit="mm"),
            suggestion="Choose a 3D process, or redesign the part as a flat profile "
            "with bends.",
            basis="Process capability.",
        )
    ]


def _enclosed_void(geometry: dict, config: AnalysisConfig, limits: ProcessLimits) -> list[Finding]:
    """A sealed internal cavity cannot be cut, and cannot be moulded either.

    More than one shell means the solid encloses a void with no opening: a
    cutter cannot reach it, and a mould core could never be withdrawn. Additive
    processes can build it, but the trapped material has to get out.
    """
    shells = (geometry.get("topology") or {}).get("shells")
    if not shells or shells < 2:
        return []

    voids = shells - 1
    measured = Measurement(name="Enclosed voids", value=voids)
    where = [
        Location(**v["center"], label=f"Sealed cavity, about {v['size_mm']:.0f} mm across", size_mm=v["size_mm"])
        for v in (geometry.get("features") or {}).get("voids", [])
    ]
    subtractive = {Process.CNC_MACHINING, Process.SHEET_LASER_CUTTING}
    moulded = {Process.INJECTION_MOLDING}

    if config.process in subtractive:
        return [
            Finding(
                id="enclosed_void",
                severity=Severity.HIGH,
                title="Part encloses a sealed cavity",
                detail=f"The solid contains {voids} fully enclosed void(s). A cutter "
                "cannot reach inside a sealed cavity, so the part cannot be made in "
                f"one piece by {limits.label}.",
                measured=measured,
                locations=where,
                suggestion="Split the part for assembly, add an access opening, or use "
                "an additive process.",
                basis="Process capability.",
            )
        ]
    if config.process in moulded:
        return [
            Finding(
                id="enclosed_void",
                severity=Severity.HIGH,
                title="Sealed cavity cannot be moulded",
                detail=f"The solid contains {voids} fully enclosed void(s). The core "
                "forming such a cavity could not be withdrawn from the mould.",
                measured=measured,
                locations=where,
                suggestion="Redesign as two moulded halves to be joined, or use an "
                "additive process.",
                basis="Process capability.",
            )
        ]
    return [
        Finding(
            id="enclosed_void",
            severity=Severity.LOW,
            title="Sealed cavity traps build material",
            detail=f"The solid contains {voids} enclosed void(s). Additive processes can "
            "build them, but trapped powder or resin cannot escape.",
            measured=measured,
            locations=where,
            suggestion="Add drainage or escape holes to the cavity.",
            basis="Powder and resin process behaviour.",
        )
    ]


def _quantity_fit(config: AnalysisConfig) -> list[Finding]:
    """Process economics: tooling has to be paid for by the parts it makes."""
    if config.process is Process.INJECTION_MOLDING and config.quantity < 500:
        return [
            Finding(
                id="moulding_low_quantity",
                severity=Severity.MEDIUM,
                title="Quantity is low for injection moulding",
                detail=f"A mould costs thousands regardless of how many parts it makes. "
                f"At {config.quantity} part(s) that tooling dominates the unit price.",
                measured=Measurement(name="Quantity", value=config.quantity),
                limit=Measurement(name="Typical break-even", value=500.0),
                suggestion="For this quantity, machining or 3D printing is usually "
                "cheaper. Run Cost Estimation to see where the crossover falls.",
                basis="Process selection guideline.",
            )
        ]
    if config.process in {Process.FDM_3D_PRINTING, Process.SLA_3D_PRINTING} and config.quantity > 1000:
        return [
            Finding(
                id="printing_high_quantity",
                severity=Severity.LOW,
                title="Quantity is high for 3D printing",
                detail=f"Printing costs roughly the same per part at any volume, so "
                f"{config.quantity} parts carries no volume discount.",
                measured=Measurement(name="Quantity", value=config.quantity),
                limit=Measurement(name="Review threshold", value=1000.0),
                suggestion="Compare against injection moulding, where tooling is spread "
                "over the run.",
                basis="Process selection guideline.",
            )
        ]
    return []


# --- helpers ---------------------------------------------------------------------
def _thin_locations(wall: dict, limit: float) -> list[Location]:
    return [
        Location(**spot["point"], label=f"{spot['thickness_mm']:.2f} mm wall", size_mm=spot["thickness_mm"])
        for spot in wall.get("thin_spots", [])
        if spot["thickness_mm"] < limit
    ]


def _hole_locations(holes: list[dict]) -> list[Location]:
    """Holes saved before locations were recorded have none; they are skipped."""
    return [
        Location(
            **h["center"],
            label=f"{h['diameter_mm']:.2f} mm hole, {h['depth_mm']:.2f} mm deep",
            size_mm=h["diameter_mm"],
        )
        for h in holes
        if h.get("center")
    ]

def _part_sizes(geometry: dict) -> list[float]:
    """Part dimensions, largest first, preferring the tightest oriented box."""
    oriented = geometry.get("oriented_box")
    if oriented and oriented.get("sizes_mm"):
        return sorted((float(s) for s in oriented["sizes_mm"]), reverse=True)
    size = (geometry.get("bounding_box") or {}).get("size")
    if not size:
        return []
    return sorted((float(size["x"]), float(size["y"]), float(size["z"])), reverse=True)


def _dims(sizes) -> str:
    return " x ".join(f"{s:.1f}" for s in sizes) + " mm"
