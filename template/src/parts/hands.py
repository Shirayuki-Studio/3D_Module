"""04_Hands: Closed manifold hand placeholders (verified watertight by check.py)."""

from __future__ import annotations
from form import SIDES, part, ball, COLORS as C


def build(config: dict) -> None:
    part("04_Hands")
    # Placeholder closed shells; replace with palm + fingers while keeping check.py manifold pass.
    for s in SIDES:
        ball("skin", (s * 118.0, 496.0, 10.0), (11.5, 18.0, 7.5), C["skin"], n=20, m=14)
