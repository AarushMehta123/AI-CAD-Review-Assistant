"""Triangle-mesh maths, tested without the CAD kernel."""

from __future__ import annotations

import numpy as np
import pytest

from app.services.cad import mesh as m

# 100 x 60 x 20 box, 12 triangles wound outward.
_V = np.array(
    [[0, 0, 0], [100, 0, 0], [100, 60, 0], [0, 60, 0],
     [0, 0, 20], [100, 0, 20], [100, 60, 20], [0, 60, 20]], dtype=float
)
_T = np.array(
    [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4],
     [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]]
)


@pytest.fixture
def box() -> m.TriangleMesh:
    return m.TriangleMesh(_V, _T)


def test_integrals(box):
    assert m.surface_area(box) == pytest.approx(18_400)
    assert m.signed_volume(box) == pytest.approx(120_000)
    assert m.centroid(box) == pytest.approx([50, 30, 10])


def test_inward_winding_is_detectable(box):
    flipped = m.TriangleMesh(_V, _T[:, ::-1])
    assert m.signed_volume(flipped) == pytest.approx(-120_000)


def test_watertightness(box):
    assert m.is_watertight(box)
    assert not m.is_watertight(m.TriangleMesh(_V, _T[:-1]))


def test_welding_joins_stl_style_triangles():
    """STL stores every corner separately; edges only connect after welding."""
    loose = m.TriangleMesh(_V[_T].reshape(-1, 3), np.arange(36).reshape(-1, 3))
    assert not m.is_watertight(loose)
    welded = m.weld(loose, tolerance=1e-6)
    assert m.is_watertight(welded)
    assert len(welded.vertices) == 8


def test_thickness_on_a_slab(box):
    w = m.wall_thickness(box, samples=300, outward=True, resolution_note="")
    assert w.samples_resolved == 300
    assert w.min_mm == pytest.approx(20)    # through the 20 mm slab
    assert w.max_mm == pytest.approx(100)   # along the long axis
    assert sum(b.count for b in w.histogram) == 300


def test_thickness_ignores_winding_when_told(box):
    """Inside-out mesh plus outward=False must give the same answer."""
    flipped = m.TriangleMesh(_V, _T[:, ::-1])
    a = m.wall_thickness(box, samples=100, outward=True, resolution_note="")
    b = m.wall_thickness(flipped, samples=100, outward=False, resolution_note="")
    assert a.min_mm == pytest.approx(b.min_mm)
    assert a.median_mm == pytest.approx(b.median_mm)
