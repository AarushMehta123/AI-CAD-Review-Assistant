"""Triangle-mesh geometry, independent of the CAD kernel.

Used two ways:

* STL files *are* meshes, so every measurement for them comes from here.
* B-Rep parts are tessellated by OCCT, and wall thickness is ray-cast against
  that tessellation. One ray caster serves every format.

Everything is deterministic: the same mesh always yields the same numbers,
including the "random" thickness samples, which use a fixed seed.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.services.cad.geometry import ThicknessBin, ThinSpot, Vec3, WallThickness

# Fixed so repeated analyses of one file agree to the last digit.
_SAMPLE_SEED = 20241

# Rays x triangles evaluated per numpy batch; bounds peak memory.
_BATCH_BUDGET = 500_000


@dataclass(frozen=True)
class TriangleMesh:
    """Vertices (N, 3) and triangle vertex indices (M, 3), in millimetres."""

    vertices: np.ndarray
    triangles: np.ndarray

    @property
    def corners(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        v, t = self.vertices, self.triangles
        return v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]


# --- integral properties ---------------------------------------------------
def surface_area(mesh: TriangleMesh) -> float:
    a, b, c = mesh.corners
    return float(0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1).sum())


def signed_volume(mesh: TriangleMesh) -> float:
    """Divergence-theorem volume; positive when triangles wind outward.

    Only meaningful for a closed mesh - callers check watertightness first.
    """
    a, b, c = mesh.corners
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def centroid(mesh: TriangleMesh) -> np.ndarray:
    """Centroid of the enclosed solid (not of the surface)."""
    a, b, c = mesh.corners
    tet = np.einsum("ij,ij->i", a, np.cross(b, c)) / 6.0
    total = tet.sum()
    if abs(total) < 1e-12:
        return (a + b + c).mean(axis=0) / 3.0
    return ((a + b + c) / 4.0 * tet[:, None]).sum(axis=0) / total


def weld(mesh: TriangleMesh, tolerance: float) -> TriangleMesh:
    """Merge vertices closer than `tolerance` and drop degenerate triangles.

    STL stores each triangle's corners independently, so neighbouring
    triangles only share an edge after welding.
    """
    keys = np.round(mesh.vertices / tolerance).astype(np.int64)
    _, first, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    tris = inverse.reshape(-1)[mesh.triangles]
    keep = (tris[:, 0] != tris[:, 1]) & (tris[:, 1] != tris[:, 2]) & (tris[:, 0] != tris[:, 2])
    return TriangleMesh(mesh.vertices[first], tris[keep])


def is_watertight(mesh: TriangleMesh) -> bool:
    """True when every edge is shared by exactly two triangles."""
    t = mesh.triangles
    if len(t) == 0:
        return False
    edges = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    edges.sort(axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    return bool(np.all(counts == 2))


# --- wall thickness ----------------------------------------------------------
def wall_thickness(
    mesh: TriangleMesh,
    *,
    samples: int,
    outward: bool,
    resolution_note: str,
) -> WallThickness | None:
    """Sample local wall thickness by casting rays through the material.

    From area-weighted random points on the surface, a ray is cast inward
    along the surface normal; the distance to the first surface it meets is
    the local wall thickness. Rays that find nothing (open or damaged
    geometry) are left unresolved, not guessed.

    `outward` says whether triangle winding points out of the material. The
    caller establishes it from the sign of the enclosed volume.
    """
    a, b, c = mesh.corners
    cross = np.cross(b - a, c - a)
    areas = 0.5 * np.linalg.norm(cross, axis=1)
    usable = areas > 1e-12
    if samples <= 0 or not usable.any():
        return None

    normals = np.zeros_like(cross)
    normals[usable] = cross[usable] / (2.0 * areas[usable, None])
    if not outward:
        normals = -normals

    rng = np.random.default_rng(_SAMPLE_SEED)
    picked = rng.choice(len(areas), size=samples, p=areas / areas.sum())
    r1 = np.sqrt(rng.random(samples))[:, None]
    r2 = rng.random(samples)[:, None]
    points = (1 - r1) * a[picked] + r1 * (1 - r2) * b[picked] + r1 * r2 * c[picked]

    extent = float(np.ptp(mesh.vertices, axis=0).max()) or 1.0
    # Start just inside the surface so a ray cannot hit its own facet.
    eps = max(extent * 1e-7, 1e-9)
    directions = -normals[picked]
    origins = points + directions * eps

    hits = _first_hits(origins, directions, a, b - a, c - a, t_min=eps)
    found = np.isfinite(hits)
    resolved = hits[found] + eps
    if resolved.size == 0:
        return None

    lo, hi = float(resolved.min()), float(resolved.max())
    if hi - lo <= max(abs(hi), 1.0) * 1e-9:
        # Uniform wall (e.g. a plain slab): numpy cannot split a zero-width
        # range into bins, and one bin is the truthful description anyway.
        counts, edges = np.array([resolved.size]), np.array([lo, hi])
    else:
        counts, edges = np.histogram(resolved, bins=10)
    return WallThickness(
        method="Ray casting along the inward surface normal from area-weighted "
        "random surface samples (fixed seed, so results are repeatable).",
        samples_requested=samples,
        samples_resolved=int(resolved.size),
        min_mm=_r(resolved.min()),
        p05_mm=_r(np.percentile(resolved, 5)),
        median_mm=_r(np.median(resolved)),
        mean_mm=_r(resolved.mean()),
        max_mm=_r(resolved.max()),
        histogram=[
            ThicknessBin(from_mm=_r(edges[i]), to_mm=_r(edges[i + 1]), count=int(counts[i]))
            for i in range(len(counts))
        ],
        thin_spots=_thin_spots(points[found], resolved, spacing=extent * 0.05),
        note=(
            f"Sampled at {resolved.size} surface points. The minimum is the "
            "thinnest sampled location, so a thin feature lying between "
            f"samples can be missed. {resolution_note}"
        ).strip(),
    )


_MAX_THIN_SPOTS = 12


def _thin_spots(points: np.ndarray, thickness: np.ndarray, *, spacing: float) -> list[ThinSpot]:
    """The thinnest sampled places, spread out so they mark distinct regions.

    Samples on one thin wall all report much the same thickness, so taking the
    lowest dozen would stack every marker on a single spot. Each pick must sit
    at least `spacing` from those already taken.
    """
    chosen: list[int] = []
    for index in np.argsort(thickness):
        if len(chosen) == _MAX_THIN_SPOTS:
            break
        if all(np.linalg.norm(points[index] - points[j]) >= spacing for j in chosen):
            chosen.append(int(index))
    return [
        ThinSpot(
            point=Vec3(x=_r(points[i][0]), y=_r(points[i][1]), z=_r(points[i][2])),
            thickness_mm=_r(thickness[i]),
        )
        for i in chosen
    ]


def _first_hits(origins, directions, v0, e1, e2, *, t_min: float) -> np.ndarray:
    """Nearest triangle distance along each ray (Moller-Trumbore, two-sided).

    Two-sided because a ray leaving the material must stop at the far wall
    whichever way that wall's triangles face. +inf where nothing is hit.
    """
    result = np.full(len(origins), np.inf)
    batch = max(1, _BATCH_BUDGET // max(1, len(v0)))

    for start in range(0, len(origins), batch):
        o = origins[start : start + batch, None, :]
        d = directions[start : start + batch, None, :]

        p = np.cross(d, e2[None])
        det = np.einsum("rmk,mk->rm", p, e1)
        ok = np.abs(det) > 1e-14
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)

        s = o - v0[None]
        u = np.einsum("rmk,rmk->rm", s, p) * inv
        q = np.cross(s, e1[None])
        v = np.einsum("rmk,rmk->rm", np.broadcast_to(d, q.shape), q) * inv
        t = np.einsum("rmk,mk->rm", q, e2) * inv

        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > t_min)
        result[start : start + batch] = np.where(hit, t, np.inf).min(axis=1)

    return result


def _r(value: float) -> float:
    """Strip floating-point noise (50.00000000000001) without losing precision.

    12 significant figures keeps exact kernel results exact. Rounding for
    display is the UI's job; the stored report keeps what was computed.
    """
    return float(f"{float(value):.12g}")


# --- export ----------------------------------------------------------------------
_STL_TRIANGLE = np.dtype(
    [
        ("normal", "<f4", (3,)),
        ("v0", "<f4", (3,)),
        ("v1", "<f4", (3,)),
        ("v2", "<f4", (3,)),
        ("attr", "<u2"),
    ]
)


def to_binary_stl(mesh: TriangleMesh, header: bytes = b"AI Engineering Design Assistant") -> bytes:
    """Serialise to binary STL: compact, and read natively by three.js.

    Normals follow the winding, so faces light correctly in the browser.
    """
    a, b, c = mesh.corners
    cross = np.cross(b - a, c - a)
    lengths = np.linalg.norm(cross, axis=1, keepdims=True)
    normals = np.divide(cross, lengths, out=np.zeros_like(cross), where=lengths > 0)

    records = np.zeros(len(mesh.triangles), dtype=_STL_TRIANGLE)
    records["normal"], records["v0"], records["v1"], records["v2"] = normals, a, b, c
    count = np.array([len(records)], dtype="<u4")
    return header[:80].ljust(80, b" ") + count.tobytes() + records.tobytes()


def from_binary_stl(data: bytes) -> TriangleMesh:
    """Read a binary STL, keeping its triangle order exactly."""
    count = int(np.frombuffer(data, dtype="<u4", count=1, offset=80)[0])
    corners = np.frombuffer(data, dtype=_STL_TRIANGLE, count=count, offset=84)
    vertices = np.stack([corners["v0"], corners["v1"], corners["v2"]], axis=1).reshape(-1, 3).astype(float)
    return TriangleMesh(vertices, np.arange(len(vertices), dtype=np.int64).reshape(-1, 3))


def triangle_thickness(mesh: TriangleMesh) -> np.ndarray:
    """Wall thickness behind every triangle, by a ray cast inward from its centre.

    The same method as the sampled statistics, applied to each triangle so the
    viewer can colour the whole part. NaN where a ray finds no opposite wall.
    """
    a, b, c = mesh.corners
    cross = np.cross(b - a, c - a)
    lengths = np.linalg.norm(cross, axis=1, keepdims=True)
    usable = lengths[:, 0] > 1e-12
    normals = np.divide(cross, lengths, out=np.zeros_like(cross), where=lengths > 0)

    # Inward is decided once for the whole part from the enclosed volume's sign,
    # so an inside-out file is measured correctly too.
    if signed_volume(mesh) < 0:
        normals = -normals

    centres = (a + b + c) / 3.0
    extent = float(np.ptp(mesh.vertices, axis=0).max()) or 1.0
    eps = max(extent * 1e-7, 1e-9)
    directions = -normals
    hits = _first_hits(centres + directions * eps, directions, a, b - a, c - a, t_min=eps) + eps

    result = np.where(np.isfinite(hits) & usable, hits, np.nan)
    return result
