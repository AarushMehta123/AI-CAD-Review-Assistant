"""Builds the review agent from configuration.

Kept out of the analyzer so that switching provider, model or turning the AI
off is a settings change, and so tests can run the whole pipeline with no
network and no local model.
"""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.services.ai.gemini import GeminiClient
from app.services.ai.ollama import OllamaClient
from app.services.ai.openai_compat import OpenAiCompatibleClient
from app.services.ai.review_agent import DesignReviewAgent

NO_KEY = (
    "No AI provider is configured, so the findings above have no written "
    "interpretation. Set AIEDA_GEMINI_API_KEY, or switch to the free local "
    "provider with AIEDA_AI_PROVIDER=ollama."
)
SWITCHED_OFF = (
    "The AI review is switched off in this deployment (AIEDA_AI_PROVIDER=none). "
    "The findings above are unaffected."
)


def _backup_clients(settings: Settings, primary: str) -> tuple:
    """Whole other providers to try when the primary is out of quota.

    Free tiers run out; a second free tier is the cheapest insurance, and
    costs nothing until the first one fails.
    """
    if primary != "openrouter" and settings.openai_api_key is not None:
        key = settings.openai_api_key.get_secret_value()
        return tuple(
            _openai_client(settings, key).with_model(model)
            for model in (settings.openai_model, *settings.openai_fallback_models)
        )
    return ()


def build_review_agent(settings: Settings | None = None) -> DesignReviewAgent:
    settings = settings or get_settings()

    if settings.ai_provider == "none":
        return DesignReviewAgent(None, disabled_reason=SWITCHED_OFF)

    if settings.ai_provider == "openrouter":
        if settings.openai_api_key is None:
            return DesignReviewAgent(
                None,
                disabled_reason="No AI key is configured. Add a free OpenRouter key "
                "as AIEDA_OPENAI_API_KEY, or set your own key in Settings.",
            )
        return DesignReviewAgent(
            _openai_client(settings, settings.openai_api_key.get_secret_value()),
            fallback_models=tuple(settings.openai_fallback_models),
            fallback_when_busy=True,
            budget_seconds=settings.ai_budget_seconds,
        )

    if settings.ai_provider == "ollama":
        return DesignReviewAgent(
            OllamaClient(
                model=settings.ollama_model,
                base_url=settings.ollama_base_url,
                timeout_seconds=settings.ollama_timeout_seconds,
            ),
            fallback_models=tuple(settings.ollama_fallback_models),
        )

    if settings.gemini_api_key is None:
        return DesignReviewAgent(None, disabled_reason=NO_KEY)

    return DesignReviewAgent(
        GeminiClient(
            api_key=settings.gemini_api_key.get_secret_value(),
            model=settings.gemini_model,
            base_url=settings.gemini_base_url,
            timeout_seconds=settings.ai_timeout_seconds,
            thinking_level=settings.gemini_thinking_level or None,
        ),
        fallback_models=tuple(settings.gemini_fallback_models),
        budget_seconds=settings.ai_budget_seconds,
        backup_clients=_backup_clients(settings, "gemini"),
    )


def _openai_client(settings: Settings, api_key: str) -> OpenAiCompatibleClient:
    return OpenAiCompatibleClient(
        api_key=api_key,
        model=settings.openai_model,
        base_url=settings.openai_base_url,
        timeout_seconds=settings.openai_timeout_seconds,
    )


def build_visitor_agent(api_key: str, settings: Settings | None = None) -> DesignReviewAgent:
    """An agent using a key supplied with one request.

    The key is held only for the lifetime of this object: it is never written
    to settings, the store, or a log.
    """
    settings = settings or get_settings()
    if settings.ai_provider == "openrouter":
        return DesignReviewAgent(
            _openai_client(settings, api_key),
            fallback_models=tuple(settings.openai_fallback_models),
            fallback_when_busy=True,
            budget_seconds=settings.ai_budget_seconds,
        )
    return DesignReviewAgent(
        GeminiClient(
            api_key=api_key,
            model=settings.gemini_model,
            base_url=settings.gemini_base_url,
            timeout_seconds=settings.ai_timeout_seconds,
            thinking_level=settings.gemini_thinking_level or None,
        ),
        fallback_models=tuple(settings.gemini_fallback_models),
    )
