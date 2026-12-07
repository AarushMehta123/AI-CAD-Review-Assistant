"""Injection moulding and sheet laser cutting cost models."""

from __future__ import annotations

from app.models.enums import ManufacturingProcess as P
from app.services.costing.common import EstimateUnavailable, line, mass_kg, sizes, used
from app.services.costing.materials import Material
from app.services.costing.models import ProcessCost
from app.services.costing.rates import MACHINE_RATE, MATERIAL_PRICE, SETUP_MINUTES, Rate

# --- Injection moulding ---------------------------------------------------------------
# Tooling is the cost that decides whether moulding makes sense. Modelled as an
# aluminium single-cavity prototype tool, the cheapest real option.
TOOL_BASE = Rate(3000.0, "USD", "Mould base, design and machining of a simple single-cavity aluminium tool.")
TOOL_PER_CM2 = Rate(40.0, "USD/cm2", "Cavity size: projected area of the part on the parting plane.")
TOOL_PER_COMPLEXITY = Rate(60.0, "USD/point", "Detail to machine into the cavity, per complexity-index point.")
RUNNER_WASTE = 1.05
# Cooling time rises with the square of wall thickness: a common rule of thumb
# for commodity thermoplastics is about 2 s per mm^2 of wall.
COOLING_S_PER_MM2 = 2.0
MIN_COOLING_S = 5.0
MOULD_OPEN_CLOSE_S = 8.0


def moulding(geometry: dict, material: Material) -> ProcessCost:
    rate = MACHINE_RATE[P.INJECTION_MOLDING]
    price = MATERIAL_PRICE["pellet"][material.id]
    setup = SETUP_MINUTES[P.INJECTION_MOLDING]
    part = sizes(geometry)
    volume = geometry["mass"]["volume_mm3"]

    wall = (geometry.get("wall_thickness") or {}).get("median_mm")
    if wall is None:
        raise EstimateUnavailable(
            "Moulding cost needs the wall thickness, which could not be measured.",
            detail="Cooling time depends on wall thickness. Upload a closed solid.",
        )

    projected_cm2 = part[0] * part[1] / 100.0
    index = (geometry.get("complexity") or {}).get("index", 0.0)
    tooling = TOOL_BASE.value + TOOL_PER_CM2.value * projected_cm2 + TOOL_PER_COMPLEXITY.value * index

    cooling = max(MIN_COOLING_S, COOLING_S_PER_MM2 * wall**2)
    cycle_s = cooling + MOULD_OPEN_CLOSE_S
    kg = mass_kg(volume * RUNNER_WASTE, material)

    return ProcessCost(
        per_unit=[
            line("material", "Resin pellets", kg * price.value,
                 f"{volume / 1000:.1f} cm3 x {RUNNER_WASTE:g} runner = {kg * 1000:.1f} g x ${price.value:g}/kg"),
            line("machine", "Press time", cycle_s / 3600 * rate.value,
                 f"{cooling:.1f} s cooling ({wall:.2f} mm wall) + {MOULD_OPEN_CLOSE_S:g} s open/close "
                 f"= {cycle_s:.1f} s x ${rate.value:g}/h"),
        ],
        per_batch=[
            line("tooling", "Mould tooling", tooling,
                 f"${TOOL_BASE.value:,.0f} base + {projected_cm2:.0f} cm2 x ${TOOL_PER_CM2.value:g} "
                 f"+ complexity {index:.0f} x ${TOOL_PER_COMPLEXITY.value:g}"),
            line("setup", "Setup", setup.value / 60 * rate.value,
                 f"{setup.value:.0f} min x ${rate.value:g}/h, once per batch"),
        ],
        cycle_minutes=round(cycle_s / 60, 3),
        part_mass_g=round(mass_kg(volume, material) * 1000, 2),
        assumptions=[
            "Single-cavity aluminium prototype tool; steel production tooling costs several times more.",
            "No side actions, inserts or hot runners. Undercuts would add to the tool.",
            "Tool life is not modelled; aluminium tools suit runs up to roughly 10,000 parts.",
        ],
        rates=[
            used("Press rate", rate), used(f"{material.name} pellets", price), used("Setup", setup),
            used("Tool base", TOOL_BASE), used("Tool size", TOOL_PER_CM2),
            used("Tool detail", TOOL_PER_COMPLEXITY),
        ],
    )


# --- Sheet laser cutting -----------------------------------------------------------------
# Cutting speed falls roughly in proportion to thickness. `k` is the speed in
# mm/min for 1 mm sheet, so speed = k / thickness.
CUT_SPEED_K = {
    "al_6061_t6": 5000.0,
    "steel_1018": 6000.0,
    "stainless_304": 4500.0,
    "ti_6al_4v": 3000.0,
    "Polymer": 9000.0,
}
PIERCE_BASE_S = 0.5
PIERCE_S_PER_MM = 0.3
NESTING_WASTE = 1.15
SHEET_HANDLING_MIN = 0.5


def laser(geometry: dict, material: Material) -> ProcessCost:
    rate = MACHINE_RATE[P.SHEET_LASER_CUTTING]
    price = MATERIAL_PRICE["sheet"][material.id]
    setup = SETUP_MINUTES[P.SHEET_LASER_CUTTING]
    part = sizes(geometry)
    thickness = part[2]

    flat = (geometry.get("features") or {}).get("largest_flat_face")
    wall = (geometry.get("wall_thickness") or {}).get("median_mm")
    plate_like = (
        flat is not None
        and wall is not None
        and thickness <= 0.2 * part[1]
        and abs(wall - thickness) <= 0.2 * thickness
    )
    if not plate_like:
        raise EstimateUnavailable(
            "This part is not a flat sheet, so laser cutting cannot be priced.",
            detail=f"Laser cutting follows the outline of a constant-thickness plate. This part "
            f"measures {part[0]:.1f} x {part[1]:.1f} x {part[2]:.1f} mm.",
        )

    speed = CUT_SPEED_K.get(material.id, CUT_SPEED_K.get(material.category, 5000.0)) / thickness
    pierce_s = flat["loops"] * (PIERCE_BASE_S + PIERCE_S_PER_MM * thickness)
    minutes = flat["outline_mm"] / speed + pierce_s / 60 + SHEET_HANDLING_MIN
    blank = part[0] * part[1] * thickness * NESTING_WASTE
    kg = mass_kg(blank, material)

    return ProcessCost(
        per_unit=[
            line("material", "Sheet", kg * price.value,
                 f"{part[0]:.0f} x {part[1]:.0f} x {thickness:g} mm blank x {NESTING_WASTE:g} nesting "
                 f"= {kg * 1000:.0f} g x ${price.value:g}/kg"),
            line("machine", "Cutting time", minutes / 60 * rate.value,
                 f"{flat['outline_mm']:.0f} mm cut at {speed:.0f} mm/min + {flat['loops']} pierce(s) "
                 f"+ {SHEET_HANDLING_MIN:g} min handling = {minutes:.2f} min x ${rate.value:g}/h"),
        ],
        per_batch=[
            line("setup", "Setup", setup.value / 60 * rate.value,
                 f"{setup.value:.0f} min x ${rate.value:g}/h, once per batch"),
        ],
        cycle_minutes=round(minutes, 2),
        part_mass_g=round(mass_kg(geometry["mass"]["volume_mm3"], material) * 1000, 2),
        assumptions=[
            "Cut length is the outline of the part's largest flat face, holes included.",
            "Flat profile only: bending, tapping and deburring are not included.",
            f"Parts nested with {NESTING_WASTE - 1:.0%} sheet waste.",
        ],
        rates=[
            used("Machine rate", rate), used(f"{material.name} sheet", price), used("Setup", setup),
            used("Cut speed", Rate(round(speed), "mm/min", f"For {thickness:g} mm {material.name}.")),
        ],
    )
