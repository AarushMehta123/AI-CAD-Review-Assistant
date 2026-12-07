"""FastAPI dependency wiring.

The only place concrete implementations are chosen. Swapping the JSON store for
PostgreSQL, or local disk for S3, happens here and nowhere else.
"""

from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, Header, Request

from app.core.config import Settings, get_settings
from app.core.errors import AuthenticationError
from app.models.domain import User
from app.repositories.base import Repository
from app.repositories.json_repo import JsonRepository
from app.core.rate_limit import RateLimiter
from app.services.ai.factory import build_review_agent, build_visitor_agent
from app.services.ai.review_agent import DesignReviewAgent
from app.services.analysis_service import AnalysisService
from app.services.auth_service import AuthService
from app.services.cad.base import CadProcessor, UnimplementedCadProcessor
from app.services.cad.occt import occt_available
from app.services.geometry_service import GeometryService
from app.services.upload_service import UploadService
from app.storage.base import StorageBackend
from app.storage.local import LocalStorage


def _sql_engine():
    """The engine for the configured database URL, or None without one."""
    url = get_settings().database_url
    if url is None or not url.get_secret_value().strip():
        return None
    return _engine_for(url.get_secret_value().strip())


@lru_cache
def _engine_for(url: str):
    """One connection pool per database URL for the life of the process."""
    from app.repositories.sql_repo import make_engine

    return make_engine(url)


@lru_cache
def get_repository() -> Repository:
    engine = _sql_engine()
    if engine is not None:
        from app.repositories.sql_repo import SqlRepository

        return SqlRepository(engine)
    return JsonRepository(get_settings().db_file)


@lru_cache
def get_storage() -> StorageBackend:
    local = LocalStorage(get_settings().upload_dir)
    engine = _sql_engine()
    if engine is not None:
        from app.storage.database import DatabaseStorage

        return DatabaseStorage(engine, cache=local)
    return local


@lru_cache
def get_cad_processor() -> CadProcessor:
    """OCCT when its bindings load; otherwise a processor that says so."""
    if occt_available():
        from app.services.cad.occt_processor import OcctCadProcessor

        return OcctCadProcessor()
    return UnimplementedCadProcessor()


def get_auth_service(settings: Settings = Depends(get_settings)) -> AuthService:
    return AuthService(get_repository(), settings)


def session_token(request: Request, settings: Settings) -> str | None:
    """The session token from the cookie, or from `Authorization: Bearer`."""
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        return token
    header = request.headers.get("Authorization", "")
    scheme, _, value = header.partition(" ")
    return value.strip() or None if scheme.lower() == "bearer" else None


def get_current_user(
    request: Request,
    settings: Settings = Depends(get_settings),
    auth: AuthService = Depends(get_auth_service),
) -> User:
    """The signed-in account. Every route that touches saved work needs one."""
    user = auth.user_for_token(session_token(request, settings))
    if user is None:
        raise AuthenticationError("Sign in to continue.")
    return user


def get_geometry_service() -> GeometryService:
    return GeometryService(get_repository(), get_storage(), get_cad_processor())


def get_upload_service(
    settings: Settings = Depends(get_settings),
) -> UploadService:
    return UploadService(get_repository(), get_storage(), settings)


# Providers where a review spends the operator's quota or money.
_METERED_PROVIDERS = {"openrouter", "gemini"}

VISITOR_KEY_NEEDED = (
    "No AI API key was provided, so the findings above have no written "
    "interpretation. Add your own free key in Settings and run the analysis again."
)


@lru_cache
def get_rate_limiter() -> RateLimiter:
    settings = get_settings()
    return RateLimiter(
        per_hour_per_caller=settings.ai_requests_per_hour_per_visitor,
        per_day_total=settings.ai_requests_per_day_shared,
    )


def get_review_agent(
    request: Request,
    settings: Settings = Depends(get_settings),
    x_ai_api_key: str | None = Header(default=None, alias="X-AI-Api-Key"),
) -> DesignReviewAgent:
    """Choose the agent for this request.

    A visitor's own key spends the visitor's quota, so it is used as given and
    not rate limited here. The operator's shared key is limited, so that one
    visitor cannot use up the day for everyone else. Either way, failure is a
    reported state: the design findings never depend on it.
    """
    visitor_key = (x_ai_api_key or "").strip()
    if visitor_key:
        if not settings.allow_visitor_api_key:
            return DesignReviewAgent(
                None,
                disabled_reason="This deployment does not accept visitor API keys.",
            )
        return build_visitor_agent(visitor_key, settings)

    agent = build_review_agent(settings)
    if (
        agent.client is None
        and settings.ai_provider in _METERED_PROVIDERS
        and settings.allow_visitor_api_key
    ):
        # No shared key: the visitor brings their own. Tell them, not the operator.
        return DesignReviewAgent(None, disabled_reason=VISITOR_KEY_NEEDED)
    if agent.client is None or settings.ai_provider not in _METERED_PROVIDERS:
        # Nothing shared to protect: no provider, or a local model that costs
        # the operator nothing per call.
        return agent

    caller = request.client.host if request.client else "unknown"
    decision = get_rate_limiter().check(caller)
    if not decision.allowed:
        return DesignReviewAgent(None, disabled_reason=decision.reason)
    return agent


def get_analysis_service(
    review_agent: DesignReviewAgent = Depends(get_review_agent),
) -> AnalysisService:
    return AnalysisService(get_repository(), get_geometry_service(), review_agent)
