"""Google Gemini client for the design review agent.

Deliberately small: one JSON-in, JSON-out call. The API key travels in a
header rather than the query string so it cannot end up in server or proxy
logs, and error messages are scrubbed before they are shown to anyone.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass

import httpx

from app.services.ai.errors import AiUnavailable, ModelNotAvailable, ProviderBusy


# Attempts per request when the provider reports a capacity problem.
_TRANSIENT_ATTEMPTS = 3
_TRANSIENT_BACKOFF_SECONDS = 1.5


@dataclass(frozen=True)
class GeminiClient:
    api_key: str
    model: str
    base_url: str
    timeout_seconds: float
    # Newer models reason internally before answering, which dominates latency.
    # "low" keeps a little of that; None leaves the model's own default.
    thinking_level: str | None = None

    def with_model(self, model: str) -> "GeminiClient":
        """A copy aimed at a different model, keeping key and settings.

        An explicit method rather than `dataclasses.replace`, which rebuilds
        the object through its constructor and so breaks for any subclass or
        stand-in that does not share the dataclass signature.
        """
        return GeminiClient(
            api_key=self.api_key,
            model=model,
            base_url=self.base_url,
            timeout_seconds=self.timeout_seconds,
            thinking_level=self.thinking_level,
        )

    def generate_json(self, *, system: str, facts: dict, schema: dict) -> dict:
        """Ask for a structured answer and return it parsed.

        `responseSchema` makes the model return JSON matching our shape, which
        removes the usual parsing guesswork.
        """
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": json.dumps(facts, indent=1)}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseSchema": schema,
                # Low but non-zero: wording should vary little between runs.
                "temperature": 0.2,
            },
        }
        if self.thinking_level:
            body["generationConfig"]["thinkingConfig"] = {"thinkingLevel": self.thinking_level}
        url = f"{self.base_url.rstrip('/')}/models/{self.model}:generateContent"

        # 503 means the model is momentarily out of capacity, not that the
        # request is wrong. Newer models see this often enough that one attempt
        # fails most reviews, so back off briefly and try again.
        for attempt in range(_TRANSIENT_ATTEMPTS):
            response = self._post(url, body)
            if response.status_code != 503 or attempt == _TRANSIENT_ATTEMPTS - 1:
                break
            time.sleep(_TRANSIENT_BACKOFF_SECONDS * (attempt + 1))

        if response.status_code == 404:
            raise ModelNotAvailable(self._explain(response))
        if response.status_code != 200:
            raise AiUnavailable(self._explain(response))

        return self._extract(response.json())

    def _post(self, url: str, body: dict) -> httpx.Response:
        try:
            return httpx.post(
                url,
                json=body,
                headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
                timeout=self.timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise AiUnavailable(
                f"The AI provider did not respond within {self.timeout_seconds:.0f} seconds."
            ) from exc
        except httpx.HTTPError as exc:
            raise AiUnavailable(f"Could not reach the AI provider: {type(exc).__name__}.") from exc
        return response

    @staticmethod
    def _explain(response: httpx.Response) -> str:
        """Turn a provider error into something actionable, without the key."""
        try:
            message = response.json().get("error", {}).get("message", "")
        except ValueError:
            message = ""
        known = {
            400: "The AI request was rejected (check the model name).",
            401: "The AI API key was not accepted.",
            403: "The AI API key was refused. Check that it is valid and enabled.",
            404: "The configured AI model was not found for this key.",
            429: "The AI provider's rate or quota limit was reached. Try again later.",
            503: "The AI model is out of capacity right now. Try again in a moment.",
        }
        base = known.get(response.status_code, f"The AI provider returned HTTP {response.status_code}.")
        # Never echo the request; a scrubbed provider message only.
        detail = message.split(". ")[0][:160] if message else ""
        return f"{base} {detail}".strip()

    @staticmethod
    def _extract(payload: dict) -> dict:
        candidates = payload.get("candidates") or []
        if not candidates:
            blocked = (payload.get("promptFeedback") or {}).get("blockReason")
            raise AiUnavailable(
                f"The AI provider returned no answer ({blocked})." if blocked
                else "The AI provider returned no answer."
            )

        candidate = candidates[0]
        if candidate.get("finishReason") not in (None, "STOP"):
            raise AiUnavailable(
                f"The AI answer was cut short ({candidate['finishReason']})."
            )
        parts = (candidate.get("content") or {}).get("parts") or []
        text = "".join(part.get("text", "") for part in parts).strip()
        if not text:
            raise AiUnavailable("The AI provider returned an empty answer.")
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise AiUnavailable("The AI answer was not valid JSON.") from exc
