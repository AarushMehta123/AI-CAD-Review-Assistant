"""Concrete analyzers.

Geometry (Goal 2), manufacturability review (Goal 3) and cost estimation
(Goal 4). Each module's `info` is what the capabilities endpoint reports.
"""

from __future__ import annotations

from app.core.errors import CadProcessingError
from app.models.enums import AnalysisModule
from app.services.analysis.base import AnalysisContext, AnalyzerInfo
from app.services.cad.occt import occt_available


class GeometryAnalyzer:
    """Reports the geometry measured by the CAD engine (Goal 2).

    Extraction itself happens once per upload in `GeometryService`; this
    analyzer surfaces that report as the task result. `implemented` follows
    whether the OCCT bindings actually load on this server.
    """

    @property
    def info(self) -> AnalyzerInfo:
        return AnalyzerInfo(
            module=AnalysisModule.GEOMETRY,
            label="Geometry Analysis",
            description=(
                "Measures bounding and oriented boxes, volume, surface area, "
                "centroid, wall thickness distribution, topology and through-"
                "holes directly from the CAD model using Open CASCADE."
            ),
            implemented=occt_available(),
            planned_in="Goal 2 (OCCT processing engine)",
        )

    def run(self, context: AnalysisContext) -> dict:
        if context.geometry is not None:
            return context.geometry
        if context.geometry_error is not None:
            raise context.geometry_error
        raise CadProcessingError("Geometry was not computed for this model.")


class ManufacturabilityAnalyzer:
    """Design-for-manufacturing review (Goal 3).

    Two layers, deliberately separated: a deterministic rule set measures the
    part against published process limits, and an AI agent explains what those
    findings mean. The rules are the authority - if the AI is unavailable the
    findings still stand, and the report says the interpretation is missing.
    """

    info = AnalyzerInfo(
        module=AnalysisModule.MANUFACTURABILITY,
        label="Manufacturability Review",
        description=(
            "Checks the measured geometry against process limits for the chosen "
            "material and process - wall thickness, hole sizes, corner radii, "
            "enclosed voids, machine envelope - then uses an AI agent to explain "
            "each finding and suggest changes."
        ),
        implemented=True,
        planned_in="Goal 3 (AI design review agent)",
        depends_on=(AnalysisModule.GEOMETRY,),
    )

    def run(self, context: AnalysisContext) -> dict:
        from app.services.ai.factory import build_review_agent
        from app.services.analysis.dfm.models import Severity
        from app.services.analysis.dfm.rules import evaluate

        # The request decides which agent this is: the operator's, a visitor's
        # own key, or one that explains why there is no interpretation.
        agent = getattr(context, "review_agent", None) or build_review_agent()

        if context.geometry is None:
            raise CadProcessingError(
                "Manufacturability review needs measured geometry.",
                detail=context.geometry_error and str(context.geometry_error) or None,
            )

        findings = evaluate(context.geometry, context.config)
        counts = {s.value: sum(1 for f in findings if f.severity is s) for s in Severity}
        review = agent.review(context.geometry, context.config, findings)

        from app.services.analysis.dfm.limits import LIMITS

        limits = LIMITS.get(context.config.process)
        return {
            "process": context.config.process.value,
            # The 3D viewer colours its wall-thickness map against this.
            "min_wall_mm": limits.min_wall_mm if limits else None,
            "findings": [f.model_dump(mode="json") for f in findings],
            "counts": counts,
            "worst_severity": findings[0].severity.value if findings else None,
            "ai_review": review.model_dump(mode="json"),
            "basis": (
                "Findings come from deterministic rules applied to measured "
                "geometry, using nominal process guidelines. Confirm limits with "
                "your supplier before committing to a design."
            ),
        }


class CostAnalyzer:
    """Manufacturing cost estimate (Goal 4).

    A deterministic model: measured geometry priced with a published rate
    book. No language model is involved, and where the inputs cannot support
    a price the task fails with the reason rather than returning a guess.
    """

    info = AnalyzerInfo(
        module=AnalysisModule.COST,
        label="Cost Estimation",
        description=(
            "Estimates unit and batch cost from measured geometry, material, "
            "process and quantity, with the arithmetic behind every line and "
            "how the unit price changes with quantity."
        ),
        implemented=True,
        planned_in="Goal 4 (cost estimation module)",
        depends_on=(AnalysisModule.GEOMETRY,),
    )

    def run(self, context: AnalysisContext) -> dict:
        from app.services.costing.estimator import estimate

        if context.geometry is None:
            raise CadProcessingError(
                "Cost estimation needs measured geometry.",
                detail=context.geometry_error and str(context.geometry_error) or None,
            )
        return estimate(context.geometry, context.config).model_dump(mode="json")
