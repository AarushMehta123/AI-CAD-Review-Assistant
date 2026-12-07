"""CAD processing interface.

`CadProcessor` is the seam between the application and the CAD kernel.
Nothing above this layer imports OCCT, so the kernel or its bindings can be
replaced without touching services, routes or the frontend.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from app.core.errors import NotImplementedYetError
from app.services.cad.geometry import GeometryReport
from app.services.cad.mesh import TriangleMesh


class CadProcessor(Protocol):
    def supports(self, extension: str) -> bool: ...

    def extract_geometry(self, file_path: Path, extension: str) -> GeometryReport:
        """Parse a CAD file into verified numeric geometry.

        Implementations compute real values or raise `CadProcessingError`.
        They never estimate.
        """
        ...

    def view_mesh(self, file_path: Path, extension: str) -> TriangleMesh:
        """Display triangles for the 3D viewer."""
        ...


class UnimplementedCadProcessor:
    """Fallback when the OCCT bindings are not installed.

    Refuses loudly rather than returning plausible-looking numbers, so a
    deployment missing the CAD kernel reports that plainly.
    """

    def supports(self, extension: str) -> bool:  # noqa: ARG002
        return False

    def extract_geometry(self, file_path: Path, extension: str) -> GeometryReport:
        raise NotImplementedYetError(
            "CAD geometry extraction is unavailable on this server.",
            detail=(
                "The Open CASCADE bindings (cadquery-ocp) are not installed, so "
                f"'{extension}' files cannot be parsed. Install the backend "
                "requirements to enable geometry analysis."
            ),
        )

    def view_mesh(self, file_path: Path, extension: str) -> TriangleMesh:
        # Same refusal as extraction: there is no kernel to read the file.
        return self.extract_geometry(file_path, extension)
