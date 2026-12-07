"""Cost estimate: a breakdown that shows its working.

A single total would be the least useful thing this module could return. The
estimate is a list of lines, each with the arithmetic that produced it, so a
reader can see which assumption drives the price and replace it with their own.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from pydantic import BaseModel, Field

DISCLAIMER = (
    "A parametric estimate from measured geometry and nominal shop rates, for "
    "comparing designs, processes and quantities. It is not a quotation: real "
    "prices depend on the supplier, tolerances, finish and market conditions."
)


class CostLine(BaseModel):
    key: str
    label: str
    amount: float = Field(description="US dollars.")
    working: str = Field(description="The arithmetic behind the amount, with its inputs.")


class QuantityPoint(BaseModel):
    quantity: int
    unit_cost: float


class RateUsed(BaseModel):
    name: str
    value: float
    unit: str
    basis: str


class CostEstimate(BaseModel):
    currency: str
    process: str
    material: str
    quantity: int

    unit_cost: float
    batch_cost: float
    unit_cost_low: float
    unit_cost_high: float

    per_unit: list[CostLine] = Field(description="Costs incurred by every part.")
    per_batch: list[CostLine] = Field(
        description="One-off costs for the run, before being shared across the parts."
    )
    amortised_per_unit: float = Field(description="Each part's share of the one-off costs.")

    tolerance: str
    finish: str
    margin_percent: float
    margin_per_unit: float = Field(
        description="Supplier margin on top of cost. Zero unless the user sets one."
    )

    cycle_minutes: float
    part_mass_g: float
    quantity_curve: list[QuantityPoint]

    assumptions: list[str]
    rates: list[RateUsed]
    rate_book_date: str
    disclaimer: str = DISCLAIMER


@dataclass
class ProcessCost:
    """What a process model returns, before it is priced at a quantity."""

    per_unit: list[CostLine]
    per_batch: list[CostLine]
    cycle_minutes: float
    part_mass_g: float
    assumptions: list[str]
    rates: list[RateUsed]
    # One-off costs repeated for every machine build, with how many parts fit.
    per_build: list[CostLine] = field(default_factory=list)
    parts_per_build: int = 1
    # Supplier margin as a fraction of cost, applied to the whole unit cost.
    margin: float = 0.0

    def fixed_total(self, quantity: int) -> float:
        builds = math.ceil(quantity / max(1, self.parts_per_build))
        return sum(l.amount for l in self.per_batch) + builds * sum(l.amount for l in self.per_build)

    def base_unit_cost(self, quantity: int) -> float:
        """Cost to make one part, before any margin."""
        return sum(l.amount for l in self.per_unit) + self.fixed_total(quantity) / quantity

    def unit_cost(self, quantity: int) -> float:
        return self.base_unit_cost(quantity) * (1 + self.margin)
