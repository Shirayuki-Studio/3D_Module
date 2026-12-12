"""06_Outfit: Layered bodice and skirt over torso."""

from __future__ import annotations
import math
from form import part, sections, tint, COLORS as C

DRESS_ROWS = [
    [224.0, 0.0,  0.0, 52.0, 36.0],
    [295.0, 0.0,  5.0, 50.0, 39.0],
    [362.0, 0.0, -1.0, 39.0, 29.0],
    [435.0, 0.0, -2.0, 62.0, 44.0],
    [540.0, 0.0, -1.0, 96.0, 66.0],
    [665.0, 0.0,  0.0, 132.0, 86.0],
]


def build(config: dict) -> None:
    part("06_Outfit")
    sections(
        "silk",
        DRESS_ROWS,
        lambda u, v, q, i, j: tint(C["cloth_white"], C["cloth_accent"], max(0.0, (v - 0.55) / 0.45) * 0.45),
        n=64,
        m=48,
        detail=lambda a, v, p, q: (
            p[0] + (v ** 1.6) * 6.5 * math.sin(a * 10.0) * math.sin(a),
            p[1],
            p[2] + (v ** 1.6) * 6.5 * math.sin(a * 10.0) * math.cos(a),
        ),
        caps=False,
    )
