"""The local provider: same contract as the hosted one, offline failures."""

from __future__ import annotations

import httpx
import pytest

from app.core.config import Settings
from app.services.ai.factory import build_review_agent
from app.services.ai.gemini import AiUnavailable, ModelNotAvailable
from app.services.ai.ollama import OllamaClient


def client(**kwargs) -> OllamaClient:
    return OllamaClient(model="aieda-reviewer", timeout_seconds=1, **kwargs)


def test_answer_is_parsed():
    payload = {"message": {"content": '{"summary": "ok", "overall_risk": "low", "notes": []}'}}
    assert client()._extract(payload)["summary"] == "ok"


def test_empty_and_malformed_answers_are_reported():
    with pytest.raises(AiUnavailable, match="empty"):
        client()._extract({"message": {"content": "   "}})
    with pytest.raises(AiUnavailable, match="not valid JSON"):
        client()._extract({"message": {"content": "I think the part is fine"}})


def test_with_model_keeps_connection_settings():
    original = client(base_url="http://example:1234", temperature=0.5)
    copy = original.with_model("qwen2.5:3b-instruct")
    assert copy.model == "qwen2.5:3b-instruct"
    assert copy.base_url == "http://example:1234"
    assert copy.temperature == 0.5


def test_ollama_not_running_explains_how_to_start_it(monkeypatch):
    def refuse(*args, **kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "post", refuse)
    with pytest.raises(AiUnavailable) as exc:
        client().generate_json(system="s", facts={}, schema={})
    assert "not reachable" in exc.value.reason
    assert "ollama serve" in exc.value.reason


def test_missing_model_says_how_to_get_it(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(404, json={"error": "not found"}))
    with pytest.raises(ModelNotAvailable) as exc:
        client().generate_json(system="s", facts={}, schema={})
    assert "ollama pull" in exc.value.reason


def test_slow_local_model_suggests_a_smaller_one(monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("too slow")

    monkeypatch.setattr(httpx, "post", timeout)
    with pytest.raises(AiUnavailable, match="smaller model"):
        client().generate_json(system="s", facts={}, schema={})


def test_request_asks_for_schema_constrained_json(monkeypatch):
    sent = {}

    def capture(url, json, timeout):
        sent.update({"url": url, "body": json})
        return httpx.Response(200, json={"message": {"content": "{}"}})

    monkeypatch.setattr(httpx, "post", capture)
    schema = {"type": "object", "properties": {"summary": {"type": "string"}}}
    client().generate_json(system="be brief", facts={"part": 1}, schema=schema)

    assert sent["url"].endswith("/api/chat")
    assert sent["body"]["format"] == schema      # constrains decoding to our shape
    assert sent["body"]["stream"] is False
    assert sent["body"]["messages"][0]["role"] == "system"
    assert sent["body"]["options"]["temperature"] == 0.2


# --- provider selection -------------------------------------------------------------
def test_local_provider_needs_no_api_key():
    """The point of the local provider: free, and nothing to configure."""
    settings = Settings(ai_provider="ollama", gemini_api_key=None)
    assert settings.ai_enabled is True
    agent = build_review_agent(settings)
    assert isinstance(agent.client, OllamaClient)
    assert agent.provider_name == "Ollama"


def test_gemini_still_selectable_and_still_needs_a_key():
    assert Settings(ai_provider="gemini", gemini_api_key=None).ai_enabled is False
    agent = build_review_agent(Settings(ai_provider="gemini", gemini_api_key=None))
    assert agent.client is None
    assert "ollama" in agent.disabled_reason.lower()  # points at the free option
