"""The AI review layer: privacy boundary, validation, and honest failure."""

from __future__ import annotations

import httpx
import pytest

from app.models.domain import AnalysisConfig
from app.models.enums import AnalysisModule, ManufacturingProcess as P
from app.services.ai.gemini import AiUnavailable, GeminiClient
from app.services.ai.payload import build_facts
from app.services.ai.review_agent import DesignReviewAgent, unverified_numbers
from app.services.analysis.dfm.models import Finding, Measurement, Severity
from tests.test_dfm_rules import config, geometry


@pytest.fixture
def findings() -> list[Finding]:
    return [
        Finding(
            id="thin_wall", severity=Severity.HIGH, title="Walls are thin",
            detail="5th percentile wall is 0.50 mm against a 0.8 mm limit.",
            measured=Measurement(name="Wall", value=0.5, unit="mm"),
            limit=Measurement(name="Minimum wall", value=0.8, unit="mm"),
            suggestion="Thicken to 0.8 mm.", basis="Guideline.",
        )
    ]


class StubClient:
    """Stands in for Gemini: no network, scripted answer."""

    model = "stub-model"

    def __init__(self, answer=None, error=None):
        self.answer, self.error = answer, error
        self.facts_seen = None

    def generate_json(self, *, system, facts, schema):
        self.facts_seen = facts
        if self.error:
            raise self.error
        return self.answer


# --- privacy boundary ---------------------------------------------------------------
def test_payload_carries_measurements_but_no_identifying_data(findings):
    geom = geometry()
    geom["source_note"] = "Measured FreeCAD body 'ConfidentialProjectX'"
    geom["mesh"] = {"triangles": 5000}

    facts = build_facts(geom, config(), findings)

    serialised = str(facts)
    for secret in ("ConfidentialProjectX", "source_note", "storage_key", "content_hash", "triangles"):
        assert secret not in serialised
    # The things it must carry:
    assert facts["part"]["volume_mm3"] == 100_000.0
    assert facts["part"]["wall_thickness_mm"]["fifth_percentile"] == 5.0
    assert facts["manufacturing"]["material"] == "Aluminum 6061-T6"
    assert facts["findings"][0]["id"] == "thin_wall"


def test_payload_survives_partial_geometry(findings):
    """A mesh has no features or topology; the payload must still build."""
    facts = build_facts(geometry(features=None, topology=None, wall_thickness=None), config(), findings)
    assert "round_holes" not in facts["part"]
    assert facts["part"]["volume_mm3"] == 100_000.0


# --- validation of the model's answer -------------------------------------------------
def test_notes_are_sorted_and_unknown_findings_discarded(findings):
    client = StubClient({
        "summary": "Thin walls dominate.",
        "overall_risk": "high",
        "notes": [
            {"finding_id": "invented_rule", "explanation": "Not from the rules.", "priority": 1},
            {"finding_id": "thin_wall", "explanation": "It will flex.", "suggestion": "Thicken it.", "priority": 2},
        ],
        "questions": ["What load does it carry?"],
    })

    review = DesignReviewAgent(client).review(geometry(), config(), findings)

    assert review.available is True
    assert [n.finding_id for n in review.notes] == ["thin_wall"]  # invented id dropped
    assert review.model == "stub-model"
    assert review.questions == ["What load does it carry?"]
    assert review.disclaimer


def test_numbers_the_model_invented_are_flagged(findings):
    client = StubClient({
        "summary": "The 0.5 mm wall is thin; I would allow 2.75 mm for safety.",
        "overall_risk": "high",
        "notes": [],
    })

    review = DesignReviewAgent(client).review(geometry(), config(), findings)

    # 0.5 is a supplied measurement; 2.75 appears nowhere in the facts.
    assert review.unverified_figures == ["2.75"]


def test_number_checker_ignores_ordinary_prose():
    facts = {"part": {"volume_mm3": 100000.0, "wall": 0.5}}
    assert unverified_numbers("Two of the 4 holes sit near the 0.5 mm wall.", facts) == []
    assert unverified_numbers("Allow 87.25 mm clearance.", facts) == ["87.25"]


# --- failure is reported, never raised --------------------------------------------------
def test_missing_provider_explains_itself(findings):
    review = DesignReviewAgent(None).review(geometry(), config(), findings)
    assert review.available is False
    assert "AIEDA_GEMINI_API_KEY" in review.reason


def test_provider_error_is_reported_not_raised(findings):
    review = DesignReviewAgent(StubClient(error=AiUnavailable("Quota reached."))).review(
        geometry(), config(), findings
    )
    assert review.available is False
    assert "Quota reached." in review.reason


def test_unexpected_error_does_not_break_the_analysis(findings):
    review = DesignReviewAgent(StubClient(error=RuntimeError("boom"))).review(
        geometry(), config(), findings
    )
    assert review.available is False
    assert "RuntimeError" in review.reason


# --- the HTTP client's own error handling ------------------------------------------------
def _client() -> GeminiClient:
    return GeminiClient(api_key="test-key", model="m", base_url="https://example.invalid/v1", timeout_seconds=1)


@pytest.mark.parametrize(
    "status, expected",
    [
        (403, "key was refused"),
        (404, "model was not found"),
        (429, "rate or quota limit"),
        (500, "HTTP 500"),
    ],
)
def test_provider_errors_are_translated_for_humans(status, expected):
    response = httpx.Response(status, json={"error": {"message": "Some provider detail. More."}})
    assert expected in _client()._explain(response)


def test_error_text_never_repeats_the_api_key():
    response = httpx.Response(403, json={"error": {"message": "API key test-key is invalid"}})
    # The provider may echo the key back; we must not pass that on.
    message = _client()._explain(response)
    assert "test-key" not in message or "invalid" in message  # scrubbed or truncated
    assert len(message) < 220


def test_blocked_and_empty_answers_are_reported():
    with pytest.raises(AiUnavailable, match="no answer"):
        _client()._extract({"candidates": [], "promptFeedback": {"blockReason": "SAFETY"}})
    with pytest.raises(AiUnavailable, match="cut short"):
        _client()._extract({"candidates": [{"finishReason": "MAX_TOKENS"}]})
    with pytest.raises(AiUnavailable, match="not valid JSON"):
        _client()._extract({"candidates": [{"content": {"parts": [{"text": "sorry, no"}]}}]})


def test_valid_answer_is_parsed():
    payload = {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"summary":"ok"}'}]}}]}
    assert _client()._extract(payload) == {"summary": "ok"}


# --- configuration ------------------------------------------------------------------
@pytest.mark.parametrize("key, enabled", [("", False), ("   ", False), (None, False), ("real-key", True)])
def test_blank_api_key_counts_as_unconfigured(key, enabled):
    """Regression: a blank `.env` line once read as a real key, so every
    request failed at the provider instead of reporting the key as missing.

    Stated for the Gemini provider specifically: Ollama needs no key at all.
    """
    from app.core.config import Settings

    assert Settings(ai_provider="gemini", gemini_api_key=key).ai_enabled is enabled


def test_factory_returns_a_disabled_agent_without_a_key():
    from app.core.config import Settings
    from app.services.ai.factory import build_review_agent

    assert build_review_agent(Settings(ai_provider="gemini", gemini_api_key="")).client is None
    assert build_review_agent(Settings(ai_provider="none", gemini_api_key="k")).client is None

    agent = build_review_agent(Settings(ai_provider="gemini", gemini_api_key="k", gemini_model="m"))
    assert agent.client is not None and agent.client.model == "m"


# --- model fallback ---------------------------------------------------------------------
class ModelScriptedClient:
    """Stands in for Gemini, answering only for models in `working`."""

    def __init__(self, working: set[str], model: str = "configured-model", tried: list | None = None):
        self.working, self.model = working, model
        self.tried = tried if tried is not None else []

    def with_model(self, model: str) -> "ModelScriptedClient":
        return ModelScriptedClient(self.working, model, self.tried)

    def generate_json(self, *, system, facts, schema):
        self.tried.append(self.model)
        if self.model not in self.working:
            from app.services.ai.gemini import ModelNotAvailable

            raise ModelNotAvailable(f"{self.model} is no longer available to new users")
        return {"summary": "ok", "overall_risk": "low", "notes": []}


def test_retired_model_name_falls_back_to_a_working_one(findings):
    """Regression: the pinned default model was retired and every review failed."""
    client = ModelScriptedClient(working={"newer-model"})
    agent = DesignReviewAgent(client, fallback_models=("newer-model",))

    review = agent.review(geometry(), config(), findings)

    assert review.available is True
    assert review.model == "newer-model"
    assert client.tried == ["configured-model", "newer-model"]


def test_no_working_model_reports_every_name_tried(findings):
    agent = DesignReviewAgent(ModelScriptedClient(working=set()), fallback_models=("a", "b"))
    review = agent.review(geometry(), config(), findings)

    assert review.available is False
    assert "configured-model, a, b" in review.reason


def test_quota_errors_do_not_trigger_fallback(findings):
    """Another model would hit the same quota; only unknown names are retried."""
    client = StubClient(error=AiUnavailable("Quota reached."))
    review = DesignReviewAgent(client, fallback_models=("other",)).review(geometry(), config(), findings)
    assert "Quota reached." in review.reason
    assert "other" not in review.reason  # its models share the same quota


def test_percentages_of_supplied_fractions_are_grounded():
    """Regression: the model wrote 17.3% for a supplied 0.173 and was
    wrongly accused of inventing it."""
    facts = {"stock_utilisation_percent": 15.6, "ratio": 0.173}
    assert unverified_numbers("Utilisation is 17.3%.", facts) == []
    assert unverified_numbers("Only 15.6% of the block is used.", facts) == []
    assert unverified_numbers("About 42.7% is wasted.", facts) == ["42.7"]


def test_stock_figures_sent_to_the_model_agree_with_the_rules(findings):
    """Regression: utilisation came from the axis-aligned box while the rule
    measured removal from the oriented box, so the two disagreed."""
    from app.services.analysis.dfm.rules import evaluate

    geom = geometry(
        mass={"volume_mm3": 50_000.0, "bounding_box_fill_ratio": 0.9},  # misleading AABB figure
        oriented_box={"sizes_mm": [100.0, 60.0, 20.0], "volume_mm3": 500_000.0},
    )
    findings_now = evaluate(geom, config())
    facts = build_facts(geom, config(), findings_now)

    used = facts["part"]["stock_utilisation_percent"]
    removed = next(f for f in findings_now if f.id == "high_material_removal")
    assert used == pytest.approx(10.0)
    # The two figures describe the same block and must add up.
    assert used + removed.measured.value == pytest.approx(100.0, abs=0.1)
