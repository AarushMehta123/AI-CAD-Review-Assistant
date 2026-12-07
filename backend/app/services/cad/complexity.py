"""Part complexity index.

There is no industry-standard complexity number, so this one is a transparent
heuristic rather than a claimed measurement. Every input is a counted
topological fact, the weights are fixed and listed here, and the report
returns the inputs alongside the index so anyone can recompute it.

It exists to rank parts relative to each other ("this bracket is simpler than
that housing"), which later cost and manufacturability modules can use as one
signal among several. It is not meaningful as an absolute value.
"""

from __future__ import annotations

import math

from app.services.cad.geometry import Complexity

# Weights sum to 1. Face count dominates because every face is typically a
# machined or moulded surface that has to be produced and inspected.
_WEIGHTS = {
    "face_count": 0.45,
    "surface_type_variety": 0.20,
    "curved_face_fraction": 0.20,
    "through_holes": 0.15,
}

# Saturation points: at or beyond these, a factor contributes its full weight.
_FACES_AT_FULL = 400
_TYPES_AT_FULL = 5
_HOLES_AT_FULL = 12


def complexity_from_topology(
    *, faces: int, surface_types: dict[str, int], through_holes: int | None
) -> Complexity:
    planar = surface_types.get("plane", 0)
    curved_fraction = 0.0 if faces == 0 else 1.0 - planar / faces

    factors = {
        # Log scale: going from 6 to 60 faces is a bigger step up in effort
        # than going from 300 to 354.
        "face_count": _clip(math.log10(max(faces, 1)) / math.log10(_FACES_AT_FULL)),
        "surface_type_variety": _clip((len(surface_types) - 1) / (_TYPES_AT_FULL - 1)),
        "curved_face_fraction": _clip(curved_fraction),
        "through_holes": _clip((through_holes or 0) / _HOLES_AT_FULL),
    }
    index = round(100 * sum(_WEIGHTS[k] * v for k, v in factors.items()), 1)

    return Complexity(
        index=index,
        band="low" if index < 30 else "moderate" if index < 60 else "high",
        basis={
            "faces": float(faces),
            "surface_types": float(len(surface_types)),
            "curved_face_fraction": round(curved_fraction, 4),
            "through_holes": float(through_holes or 0),
            **{f"weight_{k}": w for k, w in _WEIGHTS.items()},
        },
        note=(
            "Relative heuristic (0-100) from counted B-Rep features: face "
            "count, variety of surface types, share of curved faces and "
            "through-holes. Useful for comparing parts; not a standard metric."
        ),
    )


def _clip(value: float) -> float:
    return max(0.0, min(1.0, value))
