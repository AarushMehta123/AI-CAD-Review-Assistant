"""CNC machining cost model.

Machining cost is mostly time, and time follows from two measured quantities:
how much material has to be cut away (roughing) and how much surface has to be
finished. Both are scaled by how fast the chosen material can be cut.

    stock      = tightest block around the part + allowance per side
    roughing   = (stock volume - part volume) / removal rate
    finishing  = surface area / finishing rate
    cycle      = (roughing + finishing + holes) * complexity factor + handling
"""

from __future__ import annotations

from app.models.enums import ManufacturingProcess as P
from app.services.costing.common import line, mass_kg, sizes, used
from app.services.costing.materials import Material
from app.services.costing.models import ProcessCost
from app.services.costing.rates import MACHINE_RATE, MATERIAL_PRICE, SETUP_MINUTES, Rate

# Extra stock left on every side for clamping and clean-up cuts.
ALLOWANCE_MM = 3.0

# Average removal rate over a whole roughing program, cm^3 per minute. Far
# below a cutter's peak rate, because it includes repositioning and light cuts.
REMOVAL_RATE = {
    "al_6061_t6": 30.0,
    "steel_1018": 10.0,
    "stainless_304": 6.0,
    "ti_6al_4v": 3.0,
    "Polymer": 50.0,
}
# Surface finished per minute, cm^2.
FINISH_RATE = {
    "al_6061_t6": 40.0,
    "steel_1018": 20.0,
    "stainless_304": 15.0,
    "ti_6al_4v": 8.0,
    "Polymer": 60.0,
}
MINUTES_PER_HOLE = 0.3
HANDLING_MINUTES = 2.0
# Extra setup when the part is complex enough to need a second fixture.
COMPLEX_SETUP_MINUTES = 20.0


def estimate(geometry: dict, material: Material) -> ProcessCost:
    rate = MACHINE_RATE[P.CNC_MACHINING]
    price = MATERIAL_PRICE["billet"][material.id]
    setup = SETUP_MINUTES[P.CNC_MACHINING]

    part_volume = geometry["mass"]["volume_mm3"]
    area_cm2 = geometry["mass"]["surface_area_mm2"] / 100.0
    stock = [s + 2 * ALLOWANCE_MM for s in sizes(geometry)]
    stock_volume = stock[0] * stock[1] * stock[2]
    stock_kg = mass_kg(stock_volume, material)

    removal = REMOVAL_RATE.get(material.id, REMOVAL_RATE.get(material.category, 20.0))
    finish = FINISH_RATE.get(material.id, FINISH_RATE.get(material.category, 30.0))
    removed_cm3 = max(0.0, stock_volume - part_volume) / 1000.0

    features = geometry.get("features") or {}
    holes = features.get("holes") or []
    # From the hole's own dimensions, not a precomputed ratio that an older
    # cached report may not carry.
    deep = sum(1 for h in holes if h["diameter_mm"] > 0 and h["depth_mm"] / h["diameter_mm"] > 5)
    hole_minutes = MINUTES_PER_HOLE * (len(holes) + deep)  # deep holes count twice: peck drilling

    index = (geometry.get("complexity") or {}).get("index", 0.0)
    factor = 1 + 0.5 * index / 100.0
    roughing = removed_cm3 / removal
    finishing = area_cm2 / finish
    cycle = (roughing + finishing + hole_minutes) * factor + HANDLING_MINUTES

    setup_minutes = setup.value + (COMPLEX_SETUP_MINUTES if index >= 60 else 0.0)

    return ProcessCost(
        per_unit=[
            line(
                "material", "Stock material", stock_kg * price.value,
                f"{stock[0]:.0f} x {stock[1]:.0f} x {stock[2]:.0f} mm block = {stock_kg:.3f} kg "
                f"x ${price.value:g}/kg",
            ),
            line(
                "machining", "Machining time", cycle / 60 * rate.value,
                f"({roughing:.1f} min roughing {removed_cm3:.0f} cm3 + {finishing:.1f} min finishing "
                f"{area_cm2:.0f} cm2 + {hole_minutes:.1f} min for {len(holes)} hole(s)) "
                f"x {factor:.2f} complexity + {HANDLING_MINUTES:g} min handling = {cycle:.1f} min "
                f"x ${rate.value:g}/h",
            ),
        ],
        per_batch=[
            line(
                "setup", "Setup", setup_minutes / 60 * rate.value,
                f"{setup_minutes:.0f} min x ${rate.value:g}/h, once per batch",
            )
        ],
        cycle_minutes=round(cycle, 2),
        part_mass_g=round(mass_kg(part_volume, material) * 1000, 2),
        assumptions=[
            f"Cut from a solid block with {ALLOWANCE_MM:g} mm allowance on every side.",
            "One setup on a 3-axis mill; parts needing more fixtures cost more.",
            "Tolerances and surface finish are standard; tight ones add time.",
            "No heat treatment, coating or inspection beyond a first-part check.",
        ],
        rates=[
            used("Machine rate", rate),
            used(f"{material.name} stock", price),
            used("Setup", setup),
            used("Roughing rate", Rate(removal, "cm3/min", "Average over a roughing program.")),
            used("Finishing rate", Rate(finish, "cm2/min", "Finishing passes over all surfaces.")),
        ],
    )
