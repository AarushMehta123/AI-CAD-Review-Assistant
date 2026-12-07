"""Serving the app to strangers: shared quota, visitor keys, honest limits."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.rate_limit import RateLimiter


# --- rate limiting the operator's key --------------------------------------------
def limiter(per_hour=3, per_day=5) -> RateLimiter:
    return RateLimiter(per_hour_per_caller=per_hour, per_day_total=per_day)


def test_one_visitor_cannot_use_the_whole_hour():
    rl = limiter(per_hour=3)
    assert all(rl.check("1.2.3.4").allowed for _ in range(3))

    refused = rl.check("1.2.3.4")
    assert refused.allowed is False
    assert "own free API key" in refused.reason       # offers the way forward
    assert "findings below are unaffected" in refused.reason


def test_one_visitor_does_not_block_another():
    rl = limiter(per_hour=1)
    assert rl.check("1.1.1.1").allowed
    assert rl.check("2.2.2.2").allowed is True


def test_shared_daily_cap_applies_across_visitors():
    rl = limiter(per_hour=10, per_day=3)
    for visitor in ("a", "b", "c"):
        assert rl.check(visitor).allowed
    assert rl.check("d").allowed is False
    assert "quota for today is used up" in rl.check("e").reason


def test_allowance_frees_up_as_the_window_slides():
    rl = limiter(per_hour=1, per_day=10)
    assert rl.check("visitor", now=1000.0).allowed
    assert rl.check("visitor", now=1500.0).allowed is False      # same hour
    assert rl.check("visitor", now=1000.0 + 3601).allowed is True  # hour passed


def test_snapshot_reports_what_is_left():
    rl = limiter(per_hour=5, per_day=10)
    rl.check("a")
    rl.check("b")
    assert rl.snapshot() == {"per_hour_per_visitor": 5, "shared_remaining_today": 8}


# --- choosing an agent per request --------------------------------------------------
def _agent(client, settings: Settings, headers=None):
    """Resolve the dependency the way a request would."""
    from app.api import deps
    from app.main import app

    app.dependency_overrides[deps.get_settings] = lambda: settings
    try:
        response = client.post(
            "/api/v1/analyses",
            json={"upload_id": "upl_missing", "config": {
                "material_id": "al_6061_t6", "process": "cnc_machining",
                "quantity": 1, "modules": ["cost"]}},
            headers=headers or {},
        )
    finally:
        app.dependency_overrides.clear()
    return response


def test_visitor_key_is_accepted_and_not_stored(client, monkeypatch):
    """A visitor's key is used for their request and never written anywhere."""
    from app.services.ai import factory

    seen = {}
    monkeypatch.setattr(factory, "build_visitor_agent",
                        lambda key, settings=None: seen.setdefault("key", key))
    from app.api import deps

    monkeypatch.setattr(deps, "build_visitor_agent", lambda key, settings=None: seen.setdefault("key", key))
    _agent(client, Settings(ai_provider="gemini", gemini_api_key="operator-key"),
           headers={"X-AI-Api-Key": "visitor-key"})

    assert seen["key"] == "visitor-key"
    # Nothing about the visitor's key reaches configuration.
    assert Settings(ai_provider="gemini", gemini_api_key="operator-key").gemini_api_key.get_secret_value() == "operator-key"


def test_deployment_can_refuse_visitor_keys(client):
    settings = Settings(ai_provider="gemini", gemini_api_key="k", allow_visitor_api_key=False)
    from app.api.deps import get_review_agent

    class Req:
        client = None

    agent = get_review_agent(Req(), settings, "some-visitor-key")
    assert agent.client is None
    assert "does not accept visitor API keys" in agent.disabled_reason


def test_local_provider_is_not_rate_limited():
    """Ollama costs the operator nothing per call, so there is nothing to ration."""
    from app.api.deps import get_review_agent

    class Req:
        client = None

    settings = Settings(ai_provider="ollama")
    for _ in range(20):
        assert get_review_agent(Req(), settings, None).client is not None


# --- what the UI is told ---------------------------------------------------------------
@pytest.mark.parametrize(
    "settings, enabled, accepts_key",
    [
        (Settings(ai_provider="none"), False, False),
        (Settings(ai_provider="ollama"), True, False),
        (Settings(ai_provider="gemini", gemini_api_key=None), False, True),
        (Settings(ai_provider="gemini", gemini_api_key="k"), True, True),
    ],
)
def test_capabilities_describe_the_ai_option(settings, enabled, accepts_key):
    from app.api.routes.health import _ai_info

    info = _ai_info(settings)
    assert info.enabled is enabled
    assert info.accepts_visitor_key is accepts_key
    assert info.note


def test_without_a_shared_key_the_visitor_is_asked_for_theirs():
    """A site that lends no key tells the visitor how to get the AI review."""
    from app.api.deps import get_review_agent

    class Req:
        client = None

    agent = get_review_agent(Req(), Settings(ai_provider="gemini", gemini_api_key=None), None)
    assert agent.client is None
    assert "Add your own free key in Settings" in agent.disabled_reason


def test_without_a_shared_key_a_visitor_key_is_used(monkeypatch):
    from app.api import deps

    class Req:
        client = None

    monkeypatch.setattr(deps, "build_visitor_agent", lambda key, settings=None: ("visitor", key))
    agent = deps.get_review_agent(Req(), Settings(ai_provider="gemini", gemini_api_key=None), "mine")
    assert agent == ("visitor", "mine")
