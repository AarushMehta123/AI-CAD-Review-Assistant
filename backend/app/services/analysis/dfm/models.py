"""Findings produced by the manufacturability rules.

A finding is a measurement compared against a stated limit. It always carries
the number that triggered it, the limit it was compared with, and where that
limit came from - so a reader can check the reasoning rather than trust it.

The AI layer may explain a finding, but never creates one and never changes
its numbers.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class Severity(StrEnum):
    HIGH = "high"        # the part cannot be made as drawn by this process
    MEDIUM = "medium"    # makeable, but expect cost, quality or tooling problems
    LOW = "low"          # worth a look; minor cost or quality effect
    INFO = "info"        # context or a limit of the analysis, not a defect


_ORDER = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2, Severity.INFO: 3}


class Measurement(BaseModel):
    name: str
    value: float | None = None
    unit: str = ""
    text: str | None = Field(default=None, description="Used when the value is not numeric.")

    def describe(self) -> str:
        if self.text is not None:
            return f"{self.name}: {self.text}"
        return f"{self.name}: {self.value:g} {self.unit}".strip()


class Location(BaseModel):
    """Where on the part a finding applies, in model millimetres.

    Display only: lets the 3D viewer put a marker on the hole or wall in
    question. A finding about the whole part (wrong material, too large) has
    none, and says so rather than pointing somewhere arbitrary.
    """

    x: float
    y: float
    z: float
    label: str
    # Size of the feature, so a marker can be drawn to scale.
    size_mm: float | None = None


class Finding(BaseModel):
    id: str = Field(description="Stable identifier, e.g. 'thin_wall'.")
    severity: Severity
    title: str
    detail: str = Field(description="What was measured and why it matters, in plain language.")
    measured: Measurement
    limit: Measurement | None = None
    suggestion: str | None = Field(
        default=None, description="Deterministic fix, where one follows from the rule."
    )
    basis: str = Field(description="Where the limit comes from.")
    locations: list[Location] = Field(
        default=[], description="Places on the part this applies to; empty for the whole part."
    )


def sort_findings(findings: list[Finding]) -> list[Finding]:
    """Most serious first; stable within a severity so output is repeatable."""
    return sorted(findings, key=lambda f: (_ORDER[f.severity], f.id))
