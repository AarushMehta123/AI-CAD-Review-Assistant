"""Report generation seam (Goal 6)."""

from __future__ import annotations

from typing import Protocol

from app.models.domain import AnalysisJob


class ReportGenerator(Protocol):
    def generate(self, job: AnalysisJob) -> bytes:
        """Render a completed analysis job into a distributable report.

        Only completed tasks may appear. Unimplemented or failed modules must be
        reported as such rather than omitted, so a report never reads as more
        complete than the analysis behind it.
        """
        ...
