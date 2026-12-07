"""Result of the AI design review.

`available` is always meaningful: when the provider is not configured or does
not answer, the review reports why, and the deterministic findings stand on
their own.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

DISCLAIMER = (
    "AI-written interpretation of the measured findings above. The numbers come "
    "from the geometry engine and the rule set; the wording does not add "
    "engineering authority. Preliminary design assistance, not certified advice."
)


class AiNote(BaseModel):
    finding_id: str
    explanation: str
    suggestion: str | None = None
    priority: int = Field(description="1 is the most important.")


class AiReview(BaseModel):
    available: bool
    reason: str | None = Field(
        default=None, description="Why no review was produced, when unavailable."
    )
    provider: str | None = None
    model: str | None = None
    summary: str | None = None
    overall_risk: str | None = None
    notes: list[AiNote] = []
    questions: list[str] = Field(
        default=[], description="What the model would need to know to go further."
    )
    unverified_figures: list[str] = Field(
        default=[],
        description="Numbers in the AI text that do not match any supplied "
        "measurement. Shown so a reader can discount them.",
    )
    generated_in_ms: float | None = None
    disclaimer: str = DISCLAIMER

    @classmethod
    def unavailable(cls, reason: str) -> AiReview:
        return cls(available=False, reason=reason)
