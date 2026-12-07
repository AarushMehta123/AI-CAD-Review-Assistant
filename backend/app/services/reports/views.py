"""Orthographic views of the part, drawn from its own mesh.

Top, front and side projections at one shared scale, as on an engineering
drawing, so the views can be compared with each other.

Faces are lightly shaded by how squarely they face the viewer; the shape is
carried by outlines, as on a drawing: the silhouette, and feature edges where
the surface turns sharply (hole rims, corners). Faces and edges are sorted by
depth together and painted back to front, so an edge behind the part is
covered by the faces in front of it.
"""

from __future__ import annotations

import numpy as np
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors

from app.services.cad.mesh import TriangleMesh, weld
from app.services.reports.styles import INK, MUTED, RULE

# Above this, drawing every triangle makes a slow, very large PDF.
MAX_TRIANGLES = 40_000

# (name, axes projected onto the page, view direction toward the viewer)
_VIEWS = (
    ("Top", (0, 1), np.array([0.0, 0.0, 1.0])),
    ("Front", (0, 2), np.array([0.0, -1.0, 0.0])),
    ("Side", (1, 2), np.array([1.0, 0.0, 0.0])),
)
_AXIS = "XYZ"
# Faces meeting at more than this are drawn with an edge between them.
FEATURE_ANGLE_DEG = 30.0


def orthographic_views(mesh: TriangleMesh, width: float, height: float) -> Drawing | None:
    """Three views side by side, or None if the mesh cannot be drawn."""
    if len(mesh.triangles) == 0 or len(mesh.triangles) > MAX_TRIANGLES:
        return None

    # Tessellation stores each face separately; shared edges only connect after
    # welding, and edges are found from that connectivity.
    extent = mesh.vertices.max(axis=0) - mesh.vertices.min(axis=0)
    mesh = weld(mesh, tolerance=max(float(np.linalg.norm(extent)) * 1e-6, 1e-9))
    a, b, c = mesh.corners
    normals = np.cross(b - a, c - a)
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = np.divide(normals, lengths, out=np.zeros_like(normals), where=lengths > 0)
    centres = (a + b + c) / 3.0
    edges = _edges(mesh.triangles)

    gap, label_h = 10.0, 22.0
    panel_w = (width - 2 * gap) / 3
    panel_h = height - label_h

    # One scale for every view, chosen so the largest view fits its panel.
    widest = max(max(extent[i] / panel_w, extent[j] / panel_h) for _, (i, j), _ in _VIEWS)
    scale = 0.86 / widest if widest > 0 else 1.0

    drawing = Drawing(width, height)
    for index, (name, (i, j), toward) in enumerate(_VIEWS):
        x0 = index * (panel_w + gap)
        drawing.add(Rect(x0, label_h, panel_w, panel_h, fillColor=None, strokeColor=RULE, strokeWidth=0.5))
        _draw_view(drawing, mesh, normals, centres, edges, i, j, toward, scale,
                   x0 + panel_w / 2, label_h + panel_h / 2)
        drawing.add(String(x0 + panel_w / 2, 11, name, fontName="Helvetica-Bold",
                           fontSize=7.5, fillColor=INK, textAnchor="middle"))
        drawing.add(String(
            x0 + panel_w / 2, 2,
            f"{_AXIS[i]} {extent[i]:.1f} x {_AXIS[j]} {extent[j]:.1f} mm",
            fontName="Helvetica", fontSize=6.5, fillColor=MUTED, textAnchor="middle",
        ))
    return drawing


def _edges(triangles: np.ndarray) -> dict[tuple[int, int], list[int]]:
    """Each undirected edge, with the triangles that share it."""
    found: dict[tuple[int, int], list[int]] = {}
    for t, (p, q, r) in enumerate(triangles.tolist()):
        for u, v in ((p, q), (q, r), (r, p)):
            found.setdefault((u, v) if u < v else (v, u), []).append(t)
    return found


def _draw_view(drawing, mesh, normals, centres, edges, i, j, toward, scale, cx, cy) -> None:
    facing = normals @ toward
    front = facing > 1e-6
    if not front.any():
        return

    cos_feature = np.cos(np.radians(FEATURE_ANGLE_DEG))
    mid = (mesh.vertices.min(axis=0) + mesh.vertices.max(axis=0)) / 2
    projected = (mesh.vertices[:, [i, j]] - mid[[i, j]]) * scale
    depth = mesh.vertices @ toward

    items: list[tuple[float, int, int, tuple[int, int] | None]] = []
    for t in np.nonzero(front)[0]:
        items.append((float(centres[t] @ toward), 0, int(t), None))
    for edge, owners in edges.items():
        shown = [o for o in owners if front[o]]
        if not shown:
            continue
        boundary = len(owners) == 1
        silhouette = len(shown) < len(owners)
        crease = len(owners) == 2 and len(shown) == 2 and float(normals[owners[0]] @ normals[owners[1]]) < cos_feature
        if boundary or silhouette or crease:
            # Drawn just after the faces at the same depth, so it sits on top
            # of its own faces but under anything nearer.
            items.append((float(depth[list(edge)].mean()), 1, -1, edge))

    # Painter's algorithm: farthest first, so nearer faces cover them.
    items.sort(key=lambda item: (item[0], item[1]))
    for _, kind, t, edge in items:
        if kind == 0:
            tone = 0.80 + 0.14 * float(facing[t])
            shade = colors.Color(tone, tone * 0.985, tone * 0.96)
            points = []
            for vertex in mesh.triangles[t]:
                points += [cx + float(projected[vertex, 0]), cy + float(projected[vertex, 1])]
            # Stroke in the fill colour closes hairline seams between triangles.
            drawing.add(Polygon(points, fillColor=shade, strokeColor=shade, strokeWidth=0.25))
        else:
            u, v = edge
            drawing.add(Line(
                cx + float(projected[u, 0]), cy + float(projected[u, 1]),
                cx + float(projected[v, 0]), cy + float(projected[v, 1]),
                strokeColor=INK, strokeWidth=0.6, strokeLineCap=1,
            ))
