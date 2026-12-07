"""Health and capability endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_cad_processor, get_rate_limiter
from app.core.config import Settings, get_settings
from app.schemas.api import (
    AiInfo,
    CapabilitiesResponse,
    FormatInfo,
    HealthResponse,
    MaterialInfo,
    ModuleInfo,
    ProcessInfo,
)
from app.services.analysis.registry import all_analyzers
from app.services.cad.base import CadProcessor
from app.services.cad.formats import SUPPORTED_FORMATS
from app.services.costing.materials import MATERIALS

router = APIRouter(tags=["system"])

APP_VERSION = "0.2.0"

_PROCESS_LABELS = {
    "cnc_machining": "CNC Machining",
    "fdm_3d_printing": "3D Printing - FDM",
    "sla_3d_printing": "3D Printing - SLA",
    "sls_3d_printing": "3D Printing - SLS",
    "injection_molding": "Injection Molding",
    "sheet_laser_cutting": "Sheet Metal / Laser Cutting",
    "other": "Other",
}


@router.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        environment=settings.environment,
        version=APP_VERSION,
    )


@router.get("/capabilities", response_model=CapabilitiesResponse)
def capabilities(
    settings: Settings = Depends(get_settings),
    processor: CadProcessor = Depends(get_cad_processor),
) -> CapabilitiesResponse:
    """Describe what the platform currently supports.

    Drives the UI's implemented-vs-planned labelling.
    """
    return CapabilitiesResponse(
        formats=[
            FormatInfo(
                key=f.key,
                label=f.label,
                extensions=list(f.extensions),
                kind=f.kind,
                # Derived at runtime: true only if the CAD kernel loads here.
                parsing_implemented=processor.supports(f.extensions[0]),
                note=f.note,
            )
            for f in SUPPORTED_FORMATS
        ],
        materials=[
            MaterialInfo(
                id=m.id,
                name=m.name,
                category=m.category,
                density_kg_m3=m.density_kg_m3,
                yield_strength_mpa=m.yield_strength_mpa,
                elastic_modulus_gpa=m.elastic_modulus_gpa,
                note=m.note,
            )
            for m in MATERIALS
        ],
        processes=[
            ProcessInfo(id=key, label=label) for key, label in _PROCESS_LABELS.items()
        ],
        modules=[
            ModuleInfo(
                module=a.info.module,
                label=a.info.label,
                description=a.info.description,
                implemented=a.info.implemented,
                planned_in=a.info.planned_in,
                depends_on=list(a.info.depends_on),
            )
            for a in all_analyzers()
        ],
        ai=_ai_info(settings),
        max_upload_bytes=settings.max_upload_bytes,
    )


def _ai_info(settings: Settings) -> AiInfo:
    """Describe the AI option honestly, including when there is none.

    The UI uses this to decide whether to offer a key field, so a deployment
    with no provider says so rather than letting a visitor paste a key that
    would be refused.
    """
    # Providers that bill per call take a visitor's own key; a local model has
    # no per-call cost and no key to give.
    keyed = {
        "openrouter": settings.openai_api_key,
        "gemini": settings.gemini_api_key,
    }
    notes = {
        "none": "AI interpretation is switched off here. Design findings are unaffected.",
        "ollama": "Interpretation runs on a local model on the server; nothing is sent to a third party.",
        "openrouter": "Interpretation is written by a free hosted model from measured numbers "
        "only; CAD files are never sent.",
        "gemini": "Interpretation is written by Google Gemini from measured numbers only; "
        "CAD files are never sent.",
    }

    provider = settings.ai_provider
    if provider == "none":
        available = False
    elif provider in keyed:
        available = keyed[provider] is not None
    else:
        available = True  # local model needs no key

    limits = get_rate_limiter().snapshot() if available and provider in keyed else {}

    return AiInfo(
        provider=provider,
        enabled=available,
        accepts_visitor_key=settings.allow_visitor_api_key and provider in keyed,
        per_hour_per_visitor=limits.get("per_hour_per_visitor"),
        shared_remaining_today=limits.get("shared_remaining_today"),
        note=notes.get(provider, "AI interpretation is provided by the configured model."),
    )
