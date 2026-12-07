"""Open CASCADE Technology integration, via the OCP Python bindings.

Imported lazily: the rest of the application must start - and report parsing
as unavailable - on a machine where the bindings are not installed.
"""

from __future__ import annotations

from functools import lru_cache
from importlib import metadata


@lru_cache
def occt_available() -> bool:
    try:
        import OCP.STEPControl  # noqa: F401
    except ImportError:
        return False
    return True


@lru_cache
def bindings_version() -> str:
    try:
        return metadata.version("cadquery-ocp")
    except metadata.PackageNotFoundError:
        return "unknown"
