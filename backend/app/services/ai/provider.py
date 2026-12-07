"""What the review agent needs from a language model provider.

Two implementations satisfy it: `gemini.GeminiClient` (hosted, billable) and
`ollama.OllamaClient` (local, free). The agent does not know which it holds, so
switching is a configuration change.

Both raise the same two errors, which is what lets the agent treat provider
trouble as a reportable state rather than a crash:

* `ModelNotAvailable` - this model name is unknown; trying another may work.
* `AiUnavailable` - everything else; another model would not help.
"""

from __future__ import annotations

from typing import Protocol


class JsonModel(Protocol):
    """A model that answers a structured question with structured JSON."""

    model: str

    def generate_json(self, *, system: str, facts: dict, schema: dict) -> dict: ...

    def with_model(self, model: str) -> "JsonModel":
        """A copy aimed at a different model, keeping connection settings."""
        ...
