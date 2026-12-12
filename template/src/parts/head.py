"""01_Head: Cranial loft + Gaussian facial relief + vertex-color blush & eyes."""

from __future__ import annotations
import math
from form import (
    TAU, SIDES,
    bell, clamp, lerp, loft, smooth, tint, part, grid, ball, COLORS as C,
)

CRANIAL = loft([
    [48.0,  0.02,  0.0,  0.05, 0.00],
    [52.0, 22.00, -24.0, 26.0, 0.03],
    [72.0, 42.00, -47.0, 49.0, 0.07],
    [100.0, 46.5, -50.0, 55.0, 0.16],
    [125.0, 42.0, -44.0, 52.0, 0.23],
    [145.0, 36.0, -30.0, 51.0, 0.20],
    [160.0, 22.0,  -4.0, 49.0, 0.10],
    [170.0,  7.0,  26.0, 45.0, 0.02],
    [174.0,  0.05, 38.0, 38.2, 0.00],
])


def _relief(x: float, y: float) -> float:
    ax = abs(x)
    orbit = bell(ax - 20.0, 14.0)
    plane = orbit * (0.65 * bell(y - 118.0, 4.5) - 1.55 * bell(y - 130.0, 6.2) + 0.45 * bell(y - 139.0, 3.0))
    cheek = 1.2 * bell(ax - 20.0, 12.0) * bell(y - 143.0, 6.5)
    nose = 1.2 * bell(x, 5.2) * bell(y - 129.0, 8.5) + 2.8 * bell(x, 3.3) * bell(y - 140.0, 3.5)
    mouth = bell(x, 6.0) * (0.6 * bell(y - 153.5, 1.4) + 0.85 * bell(y - 156.2, 1.6) - 0.3 * bell(y - 154.9, 0.6))
    chin = 0.75 * bell(x, 9.0) * bell(y - 165.0, 3.8)
    return plane + cheek + nose + mouth + chin


def _face_z(x: float, y: float) -> float:
    _, w, r, f, k = CRANIAL(y)
    b = clamp((x / max(0.01, w)) ** 2)
    z = math.sqrt(max(0.0, 1.0 - b))
    return 0.5 * (f + r + (f - r) * z * (1.0 + k * b)) + (0.0 if y < 96 else _relief(x, y)) * smooth(0.0, 0.45, z)


def _blush(x: float, y: float, z: float):
    ax = abs(x)
    cheek = 0.30 * bell(ax - 24.0, 11.0) * bell(y - 142.0, 5.5)
    nose = 0.16 * bell(x, 4.0) * bell(y - 142.0, 3.0)
    lip = 0.40 * bell(x, 5.5) * bell(y - 155.0, 1.8)
    col = tint(C["skin_light"], C["blush"], (cheek + nose) * smooth(12.0, 32.0, z))
    return tint(col, 0xE792A0, lip * smooth(20.0, 38.0, z))


def build(config: dict) -> None:
    part("01_Head")
    grid(
        "face",
        96,
        96,
        lambda u, v, i, j: (
            (w := CRANIAL(y := lerp(48.0, 174.0, v))[1]) * math.sin(u * TAU),
            y,
            _face_z(w * math.sin(u * TAU), y) if math.cos(u * TAU) >= 0 else (
                0.5 * (CRANIAL(y)[3] + CRANIAL(y)[2] + (CRANIAL(y)[3] - CRANIAL(y)[2]) * math.cos(u * TAU))
            ),
        ),
        lambda u, v, q, i, j: _blush(q[0], q[1], q[2]),
        seam=True,
        poles=True,
    )
    # Stylized eyes
    for s in SIDES:
        ex, ey = s * 19.5, 130.5
        ez = _face_z(ex, ey) - 0.8
        ball("eyes", (ex, ey, ez), (7.2, 8.0, 3.2), C["eye_iris"], n=16, m=12)
        ball("gleam", (ex + s * 2.2, ey - 2.4, ez + 2.7), (1.8, 1.8, 1.0), 0xFFFFFF, n=10, m=8)
