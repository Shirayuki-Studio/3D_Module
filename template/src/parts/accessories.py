"""07_Accessories: Ribbon, collar jewelry, horns/wings/props."""

from __future__ import annotations
from form import X, Z, part, torus, ball, COLORS as C


def build(config: dict) -> None:
    part("07_Accessories")
    # Waist metallic belt ring + front gem
    torus("silver", (0.0, 362.0, -1.0), X, Z, 41.0, 31.0, 3.5, C["silver"], m=48, n=10)
    ball("gem", (0.0, 362.0, 31.5), (7.0, 9.0, 4.5), C["gem"], n=16, m=12)
