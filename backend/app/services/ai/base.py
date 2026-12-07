"""AI reasoning seam (Goal 3).

Architectural rule enforced by this interface: the AI agent receives
*already-computed* numeric results and returns interpretation. It never
performs the engineering calculation itself.

    CAD -> OCCT/algorithms -> verified numbers -> [this interface] -> advice

Practical consequences to preserve when implementing:
  * CAD files are never sent to an external model provider.
  * The agent's input is a structured findings payload, not raw geometry.
  * Any provider used here is a paid API and must be flagged before adoption.
"""

from __future__ import annotations

from typing import Protocol


class DesignReviewAgent(Protocol):
    def review(self, findings: dict) -> dict:
        """Interpret verified analysis findings into explanations and advice."""
        ...
