"""Worked examples baked into the local model.

This is the tuning that is actually available without a GPU: a small number of
demonstrations of the answer we want, carried in the model's own definition so
every call starts from them.

Each example is a real shape of input (facts plus findings) paired with the
answer a good reviewer would give. They teach four habits:

1. Lead with what stops the part being made.
2. Quote only the numbers supplied.
3. Give a change, not an adjective.
4. Stop early - two sentences per finding.

They are illustrative parts, not any user's data.
"""

from __future__ import annotations

import json

EXAMPLES: list[tuple[dict, dict]] = [
    (
        {
            "part": {
                "size_mm": {"x": 60.0, "y": 40.0, "z": 12.0},
                "volume_mm3": 21600.0,
                "wall_thickness_mm": {"minimum": 0.6, "fifth_percentile": 0.7, "median": 3.0},
                "holes": [{"diameter_mm": 1.5, "depth_mm": 12.0, "through": True}],
            },
            "manufacturing": {"process": "cnc machining", "material": "Aluminum 6061-T6", "quantity": 25},
            "findings": [
                {
                    "id": "thin_wall",
                    "severity": "high",
                    "title": "Walls are thinner than the process can hold",
                    "detail": "The 5th percentile wall is 0.70 mm against a 0.8 mm limit.",
                    "measured": "Wall (5th percentile): 0.7 mm",
                    "limit": "Minimum wall: 0.8 mm",
                },
                {
                    "id": "deep_hole",
                    "severity": "medium",
                    "title": "A hole is deep for its diameter",
                    "detail": "Deepest hole is 8.0 times its own diameter.",
                    "measured": "Depth / diameter: 8.0",
                    "limit": "Guideline ratio: 5.0",
                },
            ],
        },
        {
            "summary": "A 60 x 40 x 12 mm aluminium part with 0.7 mm walls in places and one "
            "1.5 mm hole running the full 12 mm depth. The thin walls are the blocking "
            "problem; the deep hole adds cycle time.",
            "overall_risk": "high",
            "notes": [
                {
                    "finding_id": "thin_wall",
                    "explanation": "At 0.7 mm the wall is below the 0.8 mm a cutter can leave "
                    "standing, so it will chatter or tear rather than cut cleanly.",
                    "suggestion": "Take the thin regions to 1.0 mm, which leaves margin above "
                    "the 0.8 mm limit for cutter deflection.",
                    "priority": 1,
                },
                {
                    "finding_id": "deep_hole",
                    "explanation": "A 1.5 mm drill going 12 mm deep is working at 8 times its "
                    "diameter, so it needs peck drilling and wanders off line.",
                    "suggestion": "Open the hole to 2.4 mm to reach a 5:1 ratio, or drill it "
                    "from both faces.",
                    "priority": 2,
                },
            ],
            "questions": ["Do the 1.5 mm holes need a position tolerance, or are they clearance holes?"],
        },
    ),
    (
        {
            "part": {
                "size_mm": {"x": 120.0, "y": 90.0, "z": 25.0},
                "volume_mm3": 180000.0,
                "wall_thickness_mm": {"minimum": 3.0, "fifth_percentile": 3.0, "median": 3.0},
            },
            "manufacturing": {"process": "fdm 3d printing", "material": "PLA", "quantity": 2},
            "findings": [],
        },
        {
            "summary": "A 120 x 90 x 25 mm PLA part with a uniform 3 mm wall. Nothing in the "
            "rule set is triggered: the walls, size and features all sit inside FDM limits.",
            "overall_risk": "low",
            "notes": [],
            "questions": [
                "Which face will sit on the build plate? Overhang angles and support are not checked.",
                "Does the part carry load along the layer direction, where printed parts are weakest?",
            ],
        },
    ),
]


def as_messages() -> list[tuple[str, str]]:
    """Examples as (user, assistant) message pairs for a Modelfile."""
    return [(json.dumps(facts, indent=1), json.dumps(answer, indent=1)) for facts, answer in EXAMPLES]
