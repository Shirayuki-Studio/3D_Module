"""02_Hair: Swept hair strands with automatic strand UV for anisotropic shader."""

from __future__ import annotations
import math
from form import SIDES, part, sweep, tint, COLORS as C


def build(config: dict) -> None:
    part("02_Hair")
    # Back hair curtain (strands automatically emit TEXCOORD_0 when mat == 'hair')
    for idx in range(-6, 7):
        ang = idx * 0.22
        r0 = 49.0
        pts = [
            [r0 * math.sin(ang) * 0.55, 58.0, -r0 * math.cos(ang) * 0.55, 11.0, 6.5],
            [r0 * math.sin(ang) * 1.02, 135.0, -r0 * math.cos(ang) * 1.05, 13.0, 7.0],
            [r0 * math.sin(ang) * 1.12, 260.0, -r0 * math.cos(ang) * 1.15 - 8.0, 12.0, 6.0],
            [r0 * math.sin(ang) * 1.18, 410.0, -r0 * math.cos(ang) * 1.10 - 16.0, 8.5, 4.5],
            [r0 * math.sin(ang) * 1.14, 515.0, -r0 * math.cos(ang) * 1.02 - 12.0, 2.5, 1.8],
        ]
        sweep("hair", pts, lambda u, v, q, i, j: tint(C["hair"], C["hair_shadow"], v * 0.35), n=12, m=28, with_uv=True)

    # Front bangs & side locks
    for s in SIDES:
        for k, (x0, x1, y1, r_base) in enumerate([(8.0, 12.0, 124.0, 7.5), (24.0, 31.0, 146.0, 8.0), (38.0, 48.0, 240.0, 9.0)]):
            pts = [
                [s * x0 * 0.5, 56.0, 30.0, r_base * 0.7, 4.5],
                [s * x0, 86.0, 52.0 - k * 5.0, r_base, 5.2],
                [s * x1, (86.0 + y1) * 0.5, 54.0 - k * 8.0, r_base * 0.78, 4.0],
                [s * (x1 + 3.0), y1, 48.0 - k * 10.0, 2.2, 1.5],
            ]
            sweep("hair", pts, lambda u, v, q, i, j: tint(C["hair"], C["hair_shadow"], v * 0.25), n=10, m=20, with_uv=True)
