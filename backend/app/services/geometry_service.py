"""Geometry extraction for stored uploads, computed once and cached.

An upload's file never changes after it is stored, so its geometry never
changes either. The first request that needs it pays for the OCCT run; every
later analysis of the same upload reuses the cached report.
"""

from __future__ import annotations

from pathlib import Path

from app.core.errors import CadProcessingError
from app.models.domain import Upload
from app.repositories.base import Repository
from app.services.cad.base import CadProcessor
from app.services.cad.geometry import SCHEMA_VERSION
import json

import numpy as np

from app.services.cad.mesh import from_binary_stl, to_binary_stl, triangle_thickness
from app.storage.base import StorageBackend


class GeometryService:
    def __init__(
        self, repo: Repository, storage: StorageBackend, processor: CadProcessor
    ) -> None:
        self.repo = repo
        self.storage = storage
        self.processor = processor

    def get_or_compute(self, upload: Upload) -> dict:
        """Return the geometry report for `upload`, computing it if needed.

        Raises `CadProcessingError` when the model cannot be measured, and
        `NotImplementedYetError` when no CAD kernel is installed. Failures are
        not cached, so a fixed deployment can retry.
        """
        cached = upload.geometry_summary
        if cached and cached.get("schema_version") == SCHEMA_VERSION:
            return cached

        if not self.storage.exists(upload.storage_key):
            raise CadProcessingError(
                "The stored model file is no longer available.",
                detail="Upload the model again to analyse it.",
            )

        report = self.processor.extract_geometry(
            self.storage.path(upload.storage_key), upload.extension
        )
        data = report.model_dump(mode="json")
        self.repo.update_upload(upload.model_copy(update={"geometry_summary": data}))
        return data

    def view_mesh_path(self, upload: Upload) -> Path:
        """Binary STL of the model for the 3D viewer, built once and cached.

        Stored beside the upload under a derived key and removed with it.
        """
        key = view_mesh_key(upload)
        if self.storage.exists(key):
            return self.storage.path(key)

        if not self.storage.exists(upload.storage_key):
            raise CadProcessingError(
                "The stored model file is no longer available.",
                detail="Upload the model again to view it.",
            )
        mesh = self.processor.view_mesh(
            self.storage.path(upload.storage_key), upload.extension
        )
        target = self.storage.path(key)
        partial = target.with_name(target.name + ".partial")
        partial.write_bytes(to_binary_stl(mesh))
        partial.replace(target)  # never serve a half-written file
        return target


    def thickness_map(self, upload: Upload) -> dict:
        """Wall thickness behind every triangle of the viewer's mesh.

        Computed from the exact mesh file the viewer downloads, so value `i`
        always belongs to triangle `i` there. Cached beside the upload.
        """
        key = thickness_map_key(upload)
        if self.storage.exists(key):
            return json.loads(self.storage.path(key).read_text(encoding="utf-8"))

        mesh = from_binary_stl(self.view_mesh_path(upload).read_bytes())
        if len(mesh.triangles) > MAX_MAP_TRIANGLES:
            raise CadProcessingError(
                "This model is too detailed for a wall-thickness map.",
                detail=f"It has {len(mesh.triangles):,} display triangles; the map is "
                f"limited to {MAX_MAP_TRIANGLES:,}. The sampled wall-thickness figures "
                "in the geometry report are unaffected.",
            )

        thickness = triangle_thickness(mesh)
        found = thickness[np.isfinite(thickness)]
        data = {
            "triangles": int(len(thickness)),
            "thickness_mm": [None if not np.isfinite(t) else round(float(t), 3) for t in thickness],
            "min_mm": round(float(found.min()), 3) if found.size else None,
            "median_mm": round(float(np.median(found)), 3) if found.size else None,
            "max_mm": round(float(found.max()), 3) if found.size else None,
            "method": "Ray cast inward from the centre of each display triangle.",
            "note": "Faces at the edge of a plate measure along its length, so read the map "
            "against walls rather than edges. Display triangles approximate curved "
            "surfaces, so values on them are close rather than exact.",
        }
        target = self.storage.path(key)
        partial = target.with_name(target.name + ".partial")
        partial.write_text(json.dumps(data), encoding="utf-8")
        partial.replace(target)
        return data


# Above this, casting one ray per triangle against every triangle is too slow
# to do inside a request.
MAX_MAP_TRIANGLES = 20_000


def thickness_map_key(upload: Upload) -> str:
    return f"{upload.id}.thickness.json"


def view_mesh_key(upload: Upload) -> str:
    return f"{upload.id}.view.stl"
