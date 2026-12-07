"""Application configuration.

All tunables live here so that deployment (Goal 8) is a matter of environment
variables rather than code edits. Values may be overridden via a `.env` file or
real environment variables prefixed with `AIEDA_`.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, field_validator

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> backend/
BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AIEDA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Engineering Design Assistant"
    api_prefix: str = "/api/v1"
    environment: str = "development"

    # Frontend origins permitted to call this API.
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # --- File handling -----------------------------------------------------
    # Uploads are written to disk because the analysis step (Goal 2) runs in a
    # separate request from the upload. Files are working data, not archives:
    # see `upload_retention_hours` and DELETE /uploads/{id}.
    data_dir: Path = BACKEND_ROOT / "var"
    # When set (e.g. a free Neon Postgres URL), accounts, records and uploaded
    # files are kept in that database, and `data_dir` is only a local cache.
    # Hosts that wipe the disk on restart need this; local development does not.
    # Also read under the names Vercel Marketplace databases (Neon, Supabase)
    # set on a connected project, so connecting one is enough.
    database_url: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "AIEDA_DATABASE_URL", "DATABASE_URL", "POSTGRES_URL"
        ),
    )
    max_upload_bytes: int = 250 * 1024 * 1024  # 250 MB
    upload_retention_hours: int = 24

    # --- AI design review (Goal 3) -----------------------------------------
    # The review agent is optional: without a key the deterministic rules still
    # run and the API reports that the AI commentary is unavailable.
    #
    # Google Gemini is an external, billable service (it has a free tier).
    # Only derived numbers and rule findings are sent - never CAD files.
    # "ollama" runs a local model: free, offline, slower. "gemini" is hosted
    # and billable. "none" disables the AI layer; the rules still run.
    ai_provider: Literal["openrouter", "ollama", "gemini", "none"] = "openrouter"
    gemini_api_key: SecretStr | None = None
    # Provider model names are retired regularly; if the configured one is not
    # found, the agent tries these in order before giving up.
    gemini_model: str = "gemini-3.8-flash"
    gemini_fallback_models: list[str] = ["gemini-3.5-flash", "gemini-flash-latest"]
    # Internal reasoning dominates review latency; "low" is measurably faster
    # at the same eval score. Set to an empty string for the model default.
    gemini_thinking_level: str = "low"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    ai_timeout_seconds: float = 45.0

    # --- OpenAI-compatible provider (OpenRouter, Groq, Cerebras, Together) ---
    # Free tiers are the point: a published deployment can serve visitors
    # without the operator paying per review.
    openai_api_key: SecretStr | None = None
    openai_base_url: str = "https://openrouter.ai/api/v1"
    # Free models are served by different upstreams with different capacity.
    # Ordered by what answered reliably when measured with `python -m evals.run`;
    # the agent moves down the list when one is busy.
    openai_model: str = "nvidia/nemotron-3-ultra-550b-a55b:free"
    openai_fallback_models: list[str] = [
        "nvidia/nemotron-3-super-120b-a12b:free",
        "dots-studio/dots-3-note-preview:free",
        "google/gemma-4-31b-it:free",
    ]
    openai_timeout_seconds: float = 45.0
    # Total wall-clock budget for one review across every model attempted.
    ai_budget_seconds: float = 75.0

    # --- Accounts ---
    # Sessions are an HttpOnly cookie, so scripts on the page can never read
    # the token. "lax" suits a frontend and API on the same site (localhost
    # ports, or app.example.com + api.example.com). A deployment that serves
    # them from unrelated sites needs "none" together with secure=True.
    session_cookie_name: str = "aieda_session"
    session_days: int = 30
    session_cookie_secure: bool = False
    session_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    # Failed sign-ins allowed per email in a 15-minute window.
    login_attempts_per_window: int = 10

    # --- Public deployment ---
    # A visitor may supply their own key, spending their own quota instead of
    # the operator's. It is used for that one request and never stored.
    allow_visitor_api_key: bool = True
    # Limits apply only to the operator's shared key, so that one visitor
    # cannot exhaust the day for everyone else.
    ai_requests_per_hour_per_visitor: int = 5
    ai_requests_per_day_shared: int = 100

    # --- Local provider (Ollama) ---
    ollama_base_url: str = "http://127.0.0.1:11434"
    # Built from backend/ai/Modelfile by `python -m ai.build_model`.
    ollama_model: str = "aieda-reviewer"
    ollama_fallback_models: list[str] = ["qwen2.5:7b-instruct", "llama3.1:8b"]
    # CPU inference is slow; a review may legitimately take a minute or two.
    ollama_timeout_seconds: float = 300.0

    @field_validator("gemini_api_key", "openai_api_key", mode="before")
    @classmethod
    def _blank_key_is_no_key(cls, value):
        """An empty or whitespace-only key means "not configured".

        `.env` templates ship with a blank `AIEDA_GEMINI_API_KEY=` line for the
        user to fill in. Without this, that blank reads as a real key and every
        request fails at the provider instead of reporting the key as missing.
        """
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def ai_enabled(self) -> bool:
        """Ollama needs no key; Gemini is useless without one."""
        if self.ai_provider == "none":
            return False
        if self.ai_provider == "ollama":
            return True
        if self.ai_provider == "openrouter":
            return self.openai_api_key is not None
        return self.gemini_api_key is not None

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def db_file(self) -> Path:
        """JSON metadata store. Replaced by PostgreSQL when persistence grows."""
        return self.data_dir / "store.json"


@lru_cache
def get_settings() -> Settings:
    return Settings()
