"""Cost estimation seam (Goal 4).

Implemented in `estimator.py`, with one module per process family (`cnc`,
`additive`, `forming`) and every price in `rates.py`. Kept behind this
interface so the models can be developed and unit-tested without the API.
"""

from __future__ import annotations

from typing import Protocol

from app.models.domain import AnalysisConfig


class CostEstimator(Protocol):
    def estimate(self, config: AnalysisConfig, geometry: dict) -> dict:
        """Return a cost breakdown derived from verified geometry.

        Must consume real geometry; it is not permitted to infer part size or
        complexity from the filename or user hints.
        """
        ...
