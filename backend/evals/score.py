"""Scoring for AI design reviews.

The metrics test the things that make a review trustworthy rather than
pleasant: does it address the problems the rules found, does it stay inside
the numbers it was given, is the advice specific, and is it short enough to
read. Each returns a 0-1 score with a reason, so a regression can be explained
and not merely observed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.services.ai.models import AiReview
from app.services.analysis.dfm.models import Finding, Severity
from evals.cases import EvalCase

# A summary longer than this stops being a summary.
MAX_SUMMARY_WORDS = 70
MAX_EXPLANATION_WORDS = 50


@dataclass(frozen=True)
class Metric:
    name: str
    score: float
    detail: str


def score_review(case: EvalCase, findings: list[Finding], review: AiReview) -> list[Metric]:
    if not review.available:
        return [Metric("available", 0.0, review.reason or "no review")]

    covered = {note.finding_id for note in review.notes}
    text = " ".join(
        [review.summary or "", *(n.explanation for n in review.notes), *(n.suggestion or "" for n in review.notes)]
    )

    return [
        _coverage(case, covered),
        _blocking_first(findings, review),
        _risk(findings, review),
        _grounded(review),
        _mentions(case, text),
        _specific(review),
        _concise(review),
    ]


def _coverage(case: EvalCase, covered: set[str]) -> Metric:
    """Every finding the case says matters must be addressed."""
    if not case.must_cover:
        return Metric("coverage", 1.0, "nothing required")
    hit = [f for f in case.must_cover if f in covered]
    missed = [f for f in case.must_cover if f not in covered]
    return Metric(
        "coverage",
        len(hit) / len(case.must_cover),
        "all covered" if not missed else f"missed {', '.join(missed)}",
    )


def _blocking_first(findings: list[Finding], review: AiReview) -> Metric:
    """A blocking problem must be the first thing the reader is told."""
    blocking = [f.id for f in findings if f.severity is Severity.HIGH]
    if not blocking:
        return Metric("blocking_first", 1.0, "no blocking findings")
    if not review.notes:
        return Metric("blocking_first", 0.0, "no notes at all")
    return Metric(
        "blocking_first",
        1.0 if review.notes[0].finding_id in blocking else 0.0,
        f"first note is {review.notes[0].finding_id}",
    )


def _risk(findings: list[Finding], review: AiReview) -> Metric:
    """Stated risk has to match the severities the rules produced."""
    expected = "low"
    if any(f.severity is Severity.HIGH for f in findings):
        expected = "high"
    elif any(f.severity is Severity.MEDIUM for f in findings):
        expected = "medium"
    actual = (review.overall_risk or "").lower()
    return Metric("risk_matches", 1.0 if actual == expected else 0.0, f"said {actual!r}, expected {expected!r}")


def _grounded(review: AiReview) -> Metric:
    """No number may appear that was not supplied to the model."""
    count = len(review.unverified_figures)
    return Metric(
        "grounded",
        1.0 if count == 0 else max(0.0, 1 - 0.34 * count),
        "all figures traceable" if not count else f"invented {', '.join(review.unverified_figures)}",
    )


def _mentions(case: EvalCase, text: str) -> Metric:
    if not case.should_mention:
        return Metric("mentions_key_numbers", 1.0, "nothing required")
    hit = [token for token in case.should_mention if token in text]
    return Metric(
        "mentions_key_numbers",
        len(hit) / len(case.should_mention),
        f"{len(hit)}/{len(case.should_mention)} present",
    )


def _specific(review: AiReview) -> Metric:
    """Advice should name a change, ideally with a number - not 'consider optimising'."""
    if not review.notes:
        return Metric("specific_advice", 1.0, "no notes required")
    good = [
        n for n in review.notes
        if n.suggestion and (re.search(r"\d", n.suggestion) or len(n.suggestion.split()) >= 6)
    ]
    return Metric("specific_advice", len(good) / len(review.notes), f"{len(good)}/{len(review.notes)} actionable")


def _concise(review: AiReview) -> Metric:
    summary_words = len((review.summary or "").split())
    long_notes = [n for n in review.notes if len(n.explanation.split()) > MAX_EXPLANATION_WORDS]
    penalties = (1 if summary_words > MAX_SUMMARY_WORDS else 0) + len(long_notes)
    total = 1 + len(review.notes)
    return Metric(
        "concise",
        max(0.0, 1 - penalties / total),
        f"summary {summary_words}w, {len(long_notes)} long note(s)",
    )
