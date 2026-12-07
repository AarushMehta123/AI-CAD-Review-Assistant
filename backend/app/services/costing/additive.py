"""3D printing cost models: FDM, SLA and SLS.

The three share a shape - material plus machine time, with a handling cost per
build - but what drives the time differs, and that difference is the point:

* FDM lays down a bead, so time follows deposited volume. Parts are not solid:
  shells are dense and the interior is sparse infill.
* SLA cures whole layers at once, so time follows height, not volume.
* SLS sinters a packed chamber, so a part pays for the share of the build its
  bounding box occupies.
"""

from __future__ import annotations

import math

from app.models.enums import ManufacturingProcess as P
from app.services.analysis.dfm.limits import LIMITS
from app.services.costing.common import line, mass_kg, sizes, used
from app.services.costing.materials import Material
from app.services.costing.models import ProcessCost
from app.services.costing.rates import (
    MACHINE_RATE,
    MATERIAL_PRICE,
    SETUP_MINUTES,
    SLA_RESIN,
    SLA_RESIN_DENSITY_KG_M3,
    Rate,
)

# --- FDM ---
SHELL_MM = 1.2            # dense outer skin: three 0.4 mm perimeters
INFILL = 0.20             # interior fill fraction
FDM_WASTE = 1.10          # supports, skirt and failed starts
FDM_RATE_CM3_H = 12.0     # deposition averaged over travel and retraction
FDM_LAYER_MM = 0.2
FDM_SECONDS_PER_LAYER = 3.0
# --- SLA ---
SLA_WASTE = 1.10
SLA_LAYER_MM = 0.05
SLA_SECONDS_PER_LAYER = 8.0
# --- SLS ---
SLS_POWDER_LOSS = 1.5     # unsintered powder that cannot be fully reused
SLS_BUILD_HOURS = 20.0
SLS_PACKING = 0.25        # share of the chamber filled by part bounding boxes
PART_SPACING_MM = 5.0


def _per_bed(process: P, part: list[float]) -> int:
    """Parts fitting side by side on the build platform, lying flat."""
    bed = sorted(LIMITS[process].envelope_mm, reverse=True)[:2]
    footprint = (part[0] + PART_SPACING_MM) * (part[1] + PART_SPACING_MM)
    return max(1, math.floor(bed[0] * bed[1] / footprint))


def _build_line(process: P):
    setup, rate = SETUP_MINUTES[process], MACHINE_RATE[process]
    labour = Rate(40.0, "USD/h", "Technician time for build handling.")
    return (
        line("build", "Build handling", setup.value / 60 * labour.value,
             f"{setup.value:.0f} min x ${labour.value:g}/h, once per build"),
        [used("Machine rate", rate), used("Build handling", setup), used("Technician", labour)],
    )


def fdm(geometry: dict, material: Material) -> ProcessCost:
    rate = MACHINE_RATE[P.FDM_3D_PRINTING]
    price = MATERIAL_PRICE["filament"][material.id]
    part = sizes(geometry)
    volume, area = geometry["mass"]["volume_mm3"], geometry["mass"]["surface_area_mm2"]

    shell = min(volume, area * SHELL_MM)
    deposited = (shell + (volume - shell) * INFILL) * FDM_WASTE
    kg = mass_kg(deposited, material)
    layers = part[2] / FDM_LAYER_MM
    hours = deposited / 1000 / FDM_RATE_CM3_H + layers * FDM_SECONDS_PER_LAYER / 3600
    build, rates = _build_line(P.FDM_3D_PRINTING)

    return ProcessCost(
        per_unit=[
            line("material", "Filament", kg * price.value,
                 f"{shell / 1000:.1f} cm3 shell + {INFILL:.0%} infill of the rest, x {FDM_WASTE:g} "
                 f"waste = {deposited / 1000:.1f} cm3 = {kg * 1000:.0f} g x ${price.value:g}/kg"),
            line("machine", "Print time", hours * rate.value,
                 f"{deposited / 1000:.1f} cm3 at {FDM_RATE_CM3_H:g} cm3/h + {layers:.0f} layers "
                 f"= {hours:.2f} h x ${rate.value:g}/h"),
        ],
        per_batch=[],
        per_build=[build],
        parts_per_build=_per_bed(P.FDM_3D_PRINTING, part),
        cycle_minutes=round(hours * 60, 1),
        part_mass_g=round(mass_kg(shell + (volume - shell) * INFILL, material) * 1000, 2),
        assumptions=[
            f"Printed flat, smallest dimension ({part[2]:.1f} mm) vertical.",
            f"{SHELL_MM:g} mm solid shell with {INFILL:.0%} infill; a solid part costs more.",
            "Support removal and surface finishing are not included.",
        ],
        rates=[*rates, used(f"{material.name} filament", price)],
    )


def sla(geometry: dict, material: Material) -> ProcessCost:
    rate = MACHINE_RATE[P.SLA_3D_PRINTING]
    part = sizes(geometry)
    volume = geometry["mass"]["volume_mm3"]

    kg = volume * SLA_WASTE * 1e-9 * SLA_RESIN_DENSITY_KG_M3
    layers = part[2] / SLA_LAYER_MM
    hours = layers * SLA_SECONDS_PER_LAYER / 3600
    per_bed = _per_bed(P.SLA_3D_PRINTING, part)
    build, rates = _build_line(P.SLA_3D_PRINTING)

    return ProcessCost(
        per_unit=[
            line("material", "Resin", kg * SLA_RESIN.value,
                 f"{volume / 1000:.1f} cm3 solid x {SLA_WASTE:g} waste = {kg * 1000:.0f} g "
                 f"x ${SLA_RESIN.value:g}/kg"),
            # Every part on the platform cures together, so they share the time.
            line("machine", "Print time", hours * rate.value / per_bed,
                 f"{layers:.0f} layers x {SLA_SECONDS_PER_LAYER:g} s = {hours:.2f} h x "
                 f"${rate.value:g}/h, shared by {per_bed} part(s) per platform"),
        ],
        per_batch=[],
        per_build=[build],
        parts_per_build=per_bed,
        cycle_minutes=round(hours * 60 / per_bed, 1),
        part_mass_g=round(volume * 1e-9 * SLA_RESIN_DENSITY_KG_M3 * 1000, 2),
        assumptions=[
            f"Printed solid in photopolymer resin, standing in for {material.name}.",
            f"Smallest dimension ({part[2]:.1f} mm) vertical; a full platform is printed.",
            "Support removal and finishing are not included.",
        ],
        rates=[*rates, used("Resin", SLA_RESIN)],
    )


def sls(geometry: dict, material: Material) -> ProcessCost:
    rate = MACHINE_RATE[P.SLS_3D_PRINTING]
    price = MATERIAL_PRICE["powder"][material.id]
    part = sizes(geometry)
    volume = geometry["mass"]["volume_mm3"]

    chamber = math.prod(LIMITS[P.SLS_3D_PRINTING].envelope_mm) * SLS_PACKING
    box = math.prod(s + PART_SPACING_MM for s in part)
    share = box / chamber
    kg = mass_kg(volume * SLS_POWDER_LOSS, material)
    hours = SLS_BUILD_HOURS * share
    build, rates = _build_line(P.SLS_3D_PRINTING)

    return ProcessCost(
        per_unit=[
            line("material", "Powder", kg * price.value,
                 f"{volume / 1000:.1f} cm3 x {SLS_POWDER_LOSS:g} refresh loss = {kg * 1000:.0f} g "
                 f"x ${price.value:g}/kg"),
            line("machine", "Share of build", hours * rate.value,
                 f"bounding box is {share:.2%} of a packed chamber x {SLS_BUILD_HOURS:g} h build "
                 f"= {hours:.2f} h x ${rate.value:g}/h"),
        ],
        per_batch=[],
        per_build=[build],
        parts_per_build=max(1, math.floor(1 / share)),
        cycle_minutes=round(hours * 60, 1),
        part_mass_g=round(mass_kg(volume, material) * 1000, 2),
        assumptions=[
            f"Chamber packed to {SLS_PACKING:.0%} by bounding box; a part pays for its share.",
            "The build is assumed full; a part printed alone costs far more.",
            "Depowdering is included in build handling; dyeing and finishing are not.",
        ],
        rates=[*rates, used(f"{material.name} powder", price)],
    )
