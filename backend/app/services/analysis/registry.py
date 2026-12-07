"""Analyzer registry.

The one place that knows which analysis modules exist. Adding a module in
Goals 2-5 is a single entry here.
"""

from __future__ import annotations

from app.models.enums import AnalysisModule
from app.services.analysis.base import Analyzer
from app.services.analysis.modules import (
    CostAnalyzer,
    GeometryAnalyzer,
    ManufacturabilityAnalyzer,
)

_REGISTRY: dict[AnalysisModule, Analyzer] = {
    AnalysisModule.GEOMETRY: GeometryAnalyzer(),
    AnalysisModule.MANUFACTURABILITY: ManufacturabilityAnalyzer(),
    AnalysisModule.COST: CostAnalyzer(),
}


def get_analyzer(module: AnalysisModule) -> Analyzer | None:
    return _REGISTRY.get(module)


def all_analyzers() -> list[Analyzer]:
    """Registry order defines the order modules appear in the UI."""
    return [_REGISTRY[m] for m in AnalysisModule if m in _REGISTRY]
