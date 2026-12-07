"""Manufacturing cost estimation (Goal 4).

Chooses the process model, prices it at the requested quantity, and shows how
the unit price moves with quantity - which is usually the more useful answer,
because it is where one process overtakes another.

It refuses rather than guesses. A part with no measurable volume, a material
the process cannot use, or a shape the process cannot make gets a stated
reason instead of a number.
"""

from __future__ import annotations

import math

from app.models.domain import AnalysisConfig
from app.models.enums import ManufacturingProcess as P
from app.services.analysis.dfm.limits import LIMITS
from app.services.costing import additive, cnc, forming
from app.services.costing.common import EstimateUnavailable, line, money, used
from app.services.costing.materials import CUSTOM_MATERIAL_ID, Material, get_material
from app.services.costing.models import CostEstimate, ProcessCost, QuantityPoint
from app.services.costing.rates import (
    CURRENCY,
    FEEDSTOCK,
    FINISH_RATE,
    MATERIAL_PRICE,
    RATE_BOOK_DATE,
    TOLERANCE_FACTOR,
    UNCERTAINTY,
)

_MODELS = {
    P.CNC_MACHINING: cnc.estimate,
    P.FDM_3D_PRINTING: additive.fdm,
    P.SLA_3D_PRINTING: additive.sla,
    P.SLS_3D_PRINTING: additive.sls,
    P.INJECTION_MOLDING: forming.moulding,
    P.SHEET_LASER_CUTTING: forming.laser,
}
CURVE_QUANTITIES = (1, 10, 100, 1000, 10000)


def estimate(geometry: dict, config: AnalysisConfig) -> CostEstimate:
    material = _material_for(config)
    _check_inputs(geometry, config, material)

    cost: ProcessCost = _MODELS[config.process](geometry, material)
    _apply_options(cost, geometry, config)
    quantity = config.quantity
    unit = cost.unit_cost(quantity)
    spread = UNCERTAINTY[config.process]

    builds = math.ceil(quantity / max(1, cost.parts_per_build))
    one_off = list(cost.per_batch) + [
        line(
            l.key, l.label, l.amount * builds,
            f"{l.working}; {builds} build(s) of up to {cost.parts_per_build} part(s)",
        )
        for l in cost.per_build
    ]

    return CostEstimate(
        currency=CURRENCY,
        process=LIMITS[config.process].label,
        material=material.name,
        quantity=quantity,
        unit_cost=money(unit),
        batch_cost=money(unit * quantity),
        unit_cost_low=money(unit * (1 - spread)),
        unit_cost_high=money(unit * (1 + spread)),
        per_unit=cost.per_unit,
        per_batch=one_off,
        amortised_per_unit=money(cost.fixed_total(quantity) / quantity),
        tolerance=config.tolerance.value,
        finish=config.finish.value,
        margin_percent=config.margin_percent,
        margin_per_unit=money(unit - cost.base_unit_cost(quantity)),
        cycle_minutes=cost.cycle_minutes,
        part_mass_g=cost.part_mass_g,
        quantity_curve=[
            QuantityPoint(quantity=q, unit_cost=money(cost.unit_cost(q)))
            for q in sorted({*CURVE_QUANTITIES, quantity})
        ],
        assumptions=[
            *cost.assumptions,
            f"Range of +/-{spread:.0%} reflects how far shop rates and quoting practice vary.",
        ],
        rates=cost.rates,
        rate_book_date=RATE_BOOK_DATE,
    )


# The line that carries process time, under either name the models use.
_PROCESS_TIME_KEYS = {"machining", "machine"}


def _apply_options(cost: ProcessCost, geometry: dict, config: AnalysisConfig) -> None:
    """Adjust a base estimate for tolerance, finish and margin.

    Kept out of the process models so each stays a description of one
    process, and so the three options behave identically across all of them.
    """
    tolerance = TOLERANCE_FACTOR[config.tolerance]
    if tolerance.value != 1.0:
        cost.per_unit = [
            line(l.key, l.label, l.amount * tolerance.value,
                 f"{l.working}; x {tolerance.value:g} for {config.tolerance.value} tolerance")
            if l.key in _PROCESS_TIME_KEYS else l
            for l in cost.per_unit
        ]
        cost.cycle_minutes = round(cost.cycle_minutes * tolerance.value, 2)
        cost.rates.append(used(f"Tolerance: {config.tolerance.value}", tolerance))
        cost.assumptions.append(
            "Tighter tolerance is modelled as extra process time. On printed or "
            "moulded parts it usually means machining the critical features afterwards."
        )

    finish = FINISH_RATE[config.finish]
    if finish.value > 0:
        area_cm2 = geometry["mass"]["surface_area_mm2"] / 100.0
        cost.per_unit.append(
            line("finish", f"Surface finish ({config.finish.value})", area_cm2 * finish.value,
                 f"{area_cm2:.0f} cm2 of surface x ${finish.value:g}/cm2")
        )
        cost.rates.append(used(f"Finish: {config.finish.value}", finish))
        cost.assumptions.append("Finish is priced over the whole surface; masking is not included.")

    if config.margin_percent > 0:
        cost.margin = config.margin_percent / 100.0
        cost.assumptions.append(
            f"A {config.margin_percent:g}% margin is added to cost, as entered. It is your "
            "figure, not a measured one."
        )


def _material_for(config: AnalysisConfig) -> Material:
    if config.material_id == CUSTOM_MATERIAL_ID:
        raise EstimateUnavailable(
            "A custom material has no price or density on record, so cost cannot be estimated.",
            detail="Choose a catalogue material to get an estimate.",
        )
    material = get_material(config.material_id)
    if material is None:
        raise EstimateUnavailable(f"Unknown material '{config.material_id}'.")
    return material


def _check_inputs(geometry: dict, config: AnalysisConfig, material: Material) -> None:
    if config.process not in _MODELS:
        raise EstimateUnavailable(
            "There is no cost model for this process.",
            detail="Choose CNC machining, 3D printing, injection moulding or laser cutting.",
        )

    limits = LIMITS[config.process]
    if material.category in limits.excluded_material_categories:
        raise EstimateUnavailable(
            f"{material.name} cannot be made by {limits.label}, so there is nothing to price.",
            detail="Choose a compatible material or a different process.",
        )

    if not (geometry.get("mass") or {}).get("volume_mm3"):
        raise EstimateUnavailable(
            "The part's volume could not be measured, so cost cannot be estimated.",
            detail="Cost depends on how much material the part contains. Upload a closed solid.",
        )

    form = FEEDSTOCK.get(config.process)
    if form and material.id not in MATERIAL_PRICE[form]:
        priced = ", ".join(sorted(get_material(m).name for m in MATERIAL_PRICE[form]))
        raise EstimateUnavailable(
            f"No {form} price is on record for {material.name}.",
            detail=f"{limits.label} is priced for: {priced}.",
        )
