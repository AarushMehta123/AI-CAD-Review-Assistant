"""OpenAI-compatible provider.

One client covers most of the services that offer a free tier - OpenRouter,
Groq, Cerebras, Together, Mistral - because they all speak the same
`/chat/completions` protocol. Switching between them is a base URL, a model
name and a key, so a published deployment is not tied to whichever service is
generous this year.

Structured output is requested as a JSON schema where the model supports it,
which is what keeps the answer parseable.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass

import httpx

from app.services.ai.errors import AiUnavailable, ModelNotAvailable, ProviderBusy

_TRANSIENT = {429, 500, 502, 503, 504}
_TRANSIENT_ATTEMPTS = 2
_BACKOFF_SECONDS = 2.0


@dataclass(frozen=True)
class OpenAiCompatibleClient:
    api_key: str
    model: str
    base_url: str = "https://openrouter.ai/api/v1"
    timeout_seconds: float = 120.0
    temperature: float = 0.2
    max_tokens: int = 1200
    # Identifies this project to OpenRouter; harmless elsewhere.
    app_name: str = "AI Engineering Design Assistant"

    def with_model(self, model: str) -> "OpenAiCompatibleClient":
        return OpenAiCompatibleClient(
            api_key=self.api_key,
            model=model,
            base_url=self.base_url,
            timeout_seconds=self.timeout_seconds,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            app_name=self.app_name,
        )

    def generate_json(self, *, system: str, facts: dict, schema: dict) -> dict:
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(facts, indent=1)},
            ],
            "temperature": self.temperature,
            # Reasoning models can spend their whole budget thinking and return
            # empty content. Cap the answer and keep deliberation short.
            "max_tokens": self.max_tokens,
            "reasoning": {"effort": "low"},
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "design_review", "strict": True, "schema": schema},
            },
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Title": self.app_name,
        }

        # Free tiers rate-limit hard and briefly. Backing off twice turns most
        # of those refusals into an answer instead of a failed review.
        for attempt in range(_TRANSIENT_ATTEMPTS):
            response = self._post(body, headers)
            if response.status_code not in _TRANSIENT or attempt == _TRANSIENT_ATTEMPTS - 1:
                break
            time.sleep(_BACKOFF_SECONDS * (attempt + 1))

        if response.status_code == 404:
            raise ModelNotAvailable(f"The provider has no model named '{self.model}'.")
        if response.status_code in _TRANSIENT:
            # Still refusing after retries: on a gateway, a different model is
            # served by a different upstream and may well answer.
            raise ProviderBusy(self._explain(response))
        if response.status_code != 200:
            raise AiUnavailable(self._explain(response))

        return self._extract(response.json())

    def _post(self, body: dict, headers: dict) -> httpx.Response:
        try:
            return httpx.post(
                f"{self.base_url.rstrip('/')}/chat/completions",
                json=body,
                headers=headers,
                # A plain number sets each phase separately, and the read
                # timer resets on every chunk - so a slow trickle can run for
                # minutes. Bounding connect and read keeps one call finite.
                timeout=httpx.Timeout(
                    self.timeout_seconds, connect=10.0, read=self.timeout_seconds
                ),
            )
        except httpx.TimeoutException as exc:
            raise AiUnavailable(
                f"The AI provider did not respond within {self.timeout_seconds:.0f} seconds."
            ) from exc
        except httpx.HTTPError as exc:
            raise AiUnavailable(f"Could not reach the AI provider: {type(exc).__name__}.") from exc

    def _explain(self, response: httpx.Response) -> str:
        try:
            message = str(response.json().get("error", {}).get("message", ""))[:160]
        except ValueError:
            message = ""
        known = {
            401: "The AI API key was not accepted.",
            402: "The AI account is out of credit. Free models may still work.",
            403: "The AI provider refused the request.",
            429: "The AI provider's free rate limit was reached. Try again shortly.",
        }
        base = known.get(
            response.status_code,
            "The AI model is busy; try again in a moment."
            if response.status_code in _TRANSIENT
            else f"The AI provider returned HTTP {response.status_code}.",
        )
        return f"{base} {message}".strip()

    @staticmethod
    def _extract(payload: dict) -> dict:
        # Some gateways report upstream failures inside a 200 response.
        if "error" in payload and not payload.get("choices"):
            raise AiUnavailable(f"The AI provider reported: {payload['error'].get('message', 'unknown error')}")

        choices = payload.get("choices") or []
        if not choices:
            raise AiUnavailable("The AI provider returned no answer.")

        message = choices[0].get("message") or {}
        content = (message.get("content") or "").strip()
        if not content:
            # Reasoning models sometimes leave `content` empty and put the
            # answer in the reasoning trace; take the JSON object from there.
            content = _json_object(message.get("reasoning") or "")
        # An empty or unparseable answer usually means this model cannot honour
        # the JSON schema. Another model often can, so treat it as a reason to
        # move on rather than to give up.
        if not content:
            raise ProviderBusy("The model returned an empty answer.")
        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            raise ProviderBusy("The model's answer was not valid JSON.") from exc


def _json_object(text: str) -> str:
    """The outermost JSON object in a block of text, or an empty string."""
    start = text.find("{")
    end = text.rfind("}")
    return text[start : end + 1].strip() if 0 <= start < end else ""
