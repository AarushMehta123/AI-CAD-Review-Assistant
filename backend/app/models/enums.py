"""Shared enumerations for the domain model."""

from __future__ import annotations

from enum import StrEnum


class TaskStatus(StrEnum):
    """Lifecycle of a single analysis task.

    `NOT_IMPLEMENTED` is a first-class state, not an error: it lets the API be
    honest that a module (Goals 2-5) has not been built, instead of returning a
    fabricated result or a fake "running" spinner that never resolves.
    """

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    NOT_IMPLEMENTED = "not_implemented"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"  # every requested task is unimplemented


class ManufacturingProcess(StrEnum):
    CNC_MACHINING = "cnc_machining"
    FDM_3D_PRINTING = "fdm_3d_printing"
    SLA_3D_PRINTING = "sla_3d_printing"
    SLS_3D_PRINTING = "sls_3d_printing"
    INJECTION_MOLDING = "injection_molding"
    SHEET_LASER_CUTTING = "sheet_laser_cutting"
    OTHER = "other"


class AnalysisModule(StrEnum):
    """The analysis capabilities the platform will offer.

    Each value maps 1:1 to an `Analyzer` in `app.services.analysis.registry`.
    """

    GEOMETRY = "geometry"
    MANUFACTURABILITY = "manufacturability"
    COST = "cost"


# Modules that once existed and were removed. Analyses saved while they existed
# still name them, so they are dropped when a saved analysis is read back
# rather than failing validation. New requests naming them are rejected.
RETIRED_MODULES = frozenset({"structural"})


class ToleranceClass(StrEnum):
    """How tightly dimensions must be held. Drives process time and inspection."""

    STANDARD = "standard"
    TIGHT = "tight"
    PRECISION = "precision"


class SurfaceFinish(StrEnum):
    """Finish applied after the part is made. Priced per unit of surface area."""

    AS_MADE = "as_made"
    SMOOTH = "smooth"
    COATED = "coated"
