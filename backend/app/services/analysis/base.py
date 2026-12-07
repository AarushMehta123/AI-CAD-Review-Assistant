"""Analyzer interface.

Every analysis capability (Goals 2-5) is an `Analyzer`. The job runner treats
them uniformly, so adding a module means writing one class and
registering it -- no changes to routes, schemas, or the frontend.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from app.models.domain import AnalysisConfig
from app.models.enums import AnalysisModule


@dataclass(frozen=True)
class AnalyzerInfo:
    """Self-description surfaced to the UI so it can label reality accurately."""

    module: AnalysisModule
    label: str
    description: str
    implemented: bool
    # Which goal in the project plan delivers this module.
    planned_in: str
    # Other modules whose output this one consumes.
    depends_on: tuple[AnalysisModule, ...] = field(default_factory=tuple)


class AnalysisContext(Protocol):
    """Inputs available to an analyzer at run time."""

    config: AnalysisConfig
    geometry: dict | None
    # Why geometry is missing, when extraction was attempted and failed.
    geometry_error: Exception | None
    # The review agent chosen for this request: the operator's, the visitor's,
    # or one that reports why no interpretation is available.
    review_agent: object | None


class Analyzer(Protocol):
    info: AnalyzerInfo

    def run(self, context: AnalysisContext) -> dict:
        """Produce a result payload, or raise `NotImplementedYetError`."""
        ...
