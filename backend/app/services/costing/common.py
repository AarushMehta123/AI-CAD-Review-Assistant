"""Shared pieces of the process cost models."""

from __future__ import annotations

from app.core.errors import AppError
from app.services.costing.materials import Material
from app.services.costing.models import CostLine, RateUsed
from app.services.costing.rates import Rate


class EstimateUnavailable(AppError):
    """The inputs cannot support an estimate, and the reason is stated.

    Raised instead of pricing a part from a guess: an estimate built on an
    unknown volume or an impossible material would be worse than none.
    """

    status_code = 422
    code = "estimate_unavailable"


def money(value: float) -> float:
    return round(float(value), 2)


def line(key: str, label: str, amount: float, working: str) -> CostLine:
    return CostLine(key=key, label=label, amount=money(amount), working=working)


def used(name: str, rate: Rate) -> RateUsed:
    return RateUsed(name=name, value=rate.value, unit=rate.unit, basis=rate.basis)


def mass_kg(volume_mm3: float, material: Material) -> float:
    """mm^3 -> m^3 is 1e-9."""
    return volume_mm3 * 1e-9 * material.density_kg_m3


def sizes(geometry: dict) -> list[float]:
    """Part dimensions, largest first, from the tightest box available."""
    oriented = geometry.get("oriented_box")
    if oriented and oriented.get("sizes_mm"):
        return sorted((float(s) for s in oriented["sizes_mm"]), reverse=True)
    size = geometry["bounding_box"]["size"]
    return sorted((float(size["x"]), float(size["y"]), float(size["z"])), reverse=True)
