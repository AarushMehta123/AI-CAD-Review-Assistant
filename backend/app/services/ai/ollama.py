"""Local model provider (Ollama).

Free, offline, and nothing leaves the machine - which suits a tool that
already refuses to send CAD files anywhere. The trade is speed: without CUDA
the model runs on the CPU, so a review takes tens of seconds rather than a few.

Ollama's `format` parameter accepts a JSON schema and constrains decoding to
match it, so the same structured-output contract used with Gemini holds here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

import httpx

from app.services.ai.errors import AiUnavailable, ModelNotAvailable

INSTALL_HINT = (
    "Start it with `ollama serve`, or install it from https://ollama.com "
    "(`winget install Ollama.Ollama`)."
)


@dataclass(frozen=True)
class OllamaClient:
    model: str
    base_url: str = "http://127.0.0.1:11434"
    timeout_seconds: float = 300.0
    temperature: float = 0.2
    # How long the model stays resident after a call. Reloading several
    # gigabytes for every review would dominate the time taken.
    keep_alive: str = "10m"
    num_ctx: int = 8192

    def with_model(self, model: str) -> "OllamaClient":
        return OllamaClient(
            model=model,
            base_url=self.base_url,
            timeout_seconds=self.timeout_seconds,
            temperature=self.temperature,
            keep_alive=self.keep_alive,
            num_ctx=self.num_ctx,
        )

    def generate_json(self, *, system: str, facts: dict, schema: dict) -> dict:
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(facts, indent=1)},
            ],
            # A JSON schema here constrains decoding, so the answer parses.
            "format": schema,
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {"temperature": self.temperature, "num_ctx": self.num_ctx},
        }

        try:
            response = httpx.post(
                f"{self.base_url.rstrip('/')}/api/chat", json=body, timeout=self.timeout_seconds
            )
        except httpx.ConnectError as exc:
            raise AiUnavailable(f"Ollama is not reachable at {self.base_url}. {INSTALL_HINT}") from exc
        except httpx.TimeoutException as exc:
            raise AiUnavailable(
                f"The local model did not answer within {self.timeout_seconds:.0f} seconds. "
                "A smaller model (for example qwen2.5:3b-instruct) will be faster on this machine."
            ) from exc
        except httpx.HTTPError as exc:
            raise AiUnavailable(f"Could not reach Ollama: {type(exc).__name__}.") from exc

        if response.status_code == 404:
            raise ModelNotAvailable(
                f"Ollama has no model named '{self.model}'. Pull it with "
                f"`ollama pull {self.model}`, or build the project model with "
                "`python -m ai.build_model`."
            )
        if response.status_code != 200:
            raise AiUnavailable(f"Ollama returned HTTP {response.status_code}: {response.text[:160]}")

        return self._extract(response.json())

    @staticmethod
    def _extract(payload: dict) -> dict:
        content = (payload.get("message") or {}).get("content", "").strip()
        if not content:
            raise AiUnavailable("The local model returned an empty answer.")
        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            raise AiUnavailable("The local model's answer was not valid JSON.") from exc
