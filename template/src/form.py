"""
Parametric 3D surface modeling primitives for Codex 3D Kit.

Drafting coordinate convention (aligned directly with 2D front reference art):
  - X: right (+), left (-)
  - Y: down (+), 0 at top of reference canvas, floor near config.drafting.floor_y (default 998)
  - Z: towards viewer (+), back (-)
Export automatically converts Y to glTF Y-up: y_up = (canvas_height - y) * meter_scale.
"""

from __future__ import annotations

import math
from typing import Callable, Iterable, Sequence
import numpy as np

PI = math.pi
TAU = 2.0 * PI
X = np.array([1.0, 0.0, 0.0], dtype=np.float64)
Y = np.array([0.0, 1.0, 0.0], dtype=np.float64)
Z = np.array([0.0, 0.0, 1.0], dtype=np.float64)
SIDES = (-1.0, 1.0)

# Global scene state (cleared by reset())
OBJECTS: list[dict] = []
_SECTION = "00_Form"
_CANVAS_HEIGHT = 1008.0


def reset(canvas_height: float = 1008.0) -> None:
    global _SECTION, _CANVAS_HEIGHT
    OBJECTS.clear()
    _SECTION = "00_Form"
    _CANVAS_HEIGHT = float(canvas_height)


def part(name: str) -> None:
    """Set active part/mesh name (prefix with 01_, 02_, ... for ordered layers)."""
    global _SECTION
    _SECTION = name


# ---- Scalar & vector math helpers ----

def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return a if x < a else (b if x > b else x)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smooth(a: float, b: float, t: float) -> float:
    if abs(b - a) < 1e-12:
        return 0.0
    u = clamp((t - a) / (b - a))
    return u * u * (3.0 - 2.0 * u)


def bell(x: float, w: float = 1.0) -> float:
    return math.exp(-(x * x) / (w * w))


def norm(v: Sequence[float]) -> np.ndarray:
    a = np.asarray(v, dtype=np.float64)
    n = float(np.linalg.norm(a))
    return a / n if n > 1e-12 else np.array([0.0, 1.0, 0.0], dtype=np.float64)


def mix(a: Sequence[float], b: Sequence[float], t: float) -> np.ndarray:
    return np.asarray(a, dtype=np.float64) * (1.0 - t) + np.asarray(b, dtype=np.float64) * t


def flip(p: Sequence[float], s: float) -> list[float]:
    return [s * p[0], *p[1:]]


def refl(pts: Sequence[Sequence[float]], s: float) -> list[list[float]]:
    return [flip(p, s) for p in pts]


# ---- Color helpers (sRGB 0..255) ----

def rgb(c) -> np.ndarray:
    if isinstance(c, int):
        return np.array([(c >> 16) & 255, (c >> 8) & 255, c & 255], dtype=np.float64)
    return np.asarray(c, dtype=np.float64)


def tint(c0, c1, t: float) -> np.ndarray:
    t = clamp(t)
    return rgb(c0) * (1.0 - t) + rgb(c1) * t


def shade(c, factor: float) -> np.ndarray:
    return np.clip(rgb(c) * factor, 0.0, 255.0)


COLORS = {
    "skin": 0xFFE8E2,
    "skin_light": 0xFFF2EB,
    "blush": 0xEE9AA8,
    "hair": 0xE6E0F2,
    "hair_shadow": 0xBEB4D6,
    "cloth_white": 0xFFFBFF,
    "cloth_accent": 0x6F5B8E,
    "cloth_dark": 0x3D3252,
    "silver": 0xD2CAE0,
    "gold": 0xE8C988,
    "gem": 0x9C7FD4,
    "eye_iris": 0x6D52A8,
    "ink": 0x2A2034,
}


# ---- Spline & loft interpolation ----

def spline(pts: Sequence[Sequence[float]], t: float) -> np.ndarray:
    """Catmull-Rom spline over arbitrary-dimension control points."""
    arr = np.asarray(pts, dtype=np.float64)
    n = len(arr)
    if n == 1:
        return arr[0].copy()
    t = clamp(t, 0.0, 1.0) * (n - 1)
    i = min(int(math.floor(t)), n - 2)
    u = t - i
    p0 = arr[max(0, i - 1)]
    p1 = arr[i]
    p2 = arr[i + 1]
    p3 = arr[min(n - 1, i + 2)]
    u2 = u * u
    u3 = u2 * u
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * u
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
    )


def at(rows: Sequence[Sequence[float]], y: float) -> np.ndarray:
    """Smoothstep-blended monotonic lookup along column 0 (typically y)."""
    arr = np.asarray(rows, dtype=np.float64)
    if y <= arr[0, 0]:
        return arr[0].copy()
    if y >= arr[-1, 0]:
        return arr[-1].copy()
    idx = int(np.searchsorted(arr[:, 0], y)) - 1
    idx = max(0, min(idx, len(arr) - 2))
    y0, y1 = arr[idx, 0], arr[idx + 1, 0]
    t = (y - y0) / max(1e-12, (y1 - y0))
    # Catmull-Rom tangent blend for C1 continuity
    p0 = arr[max(0, idx - 1)]
    p1 = arr[idx]
    p2 = arr[idx + 1]
    p3 = arr[min(len(arr) - 1, idx + 2)]
    t2 = t * t
    t3 = t2 * t
    out = 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )
    out[0] = y
    return out


def loft(rows: Sequence[Sequence[float]]) -> Callable[[float], np.ndarray]:
    arr = np.asarray(rows, dtype=np.float64)
    return lambda y: at(arr, y)


# ---- Core mesh builders ----

def _compute_vertex_normals(pos: np.ndarray, idx: np.ndarray) -> np.ndarray:
    normals = np.zeros_like(pos, dtype=np.float64)
    tris = idx.reshape(-1, 3)
    v0 = pos[tris[:, 0]]
    v1 = pos[tris[:, 1]]
    v2 = pos[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    np.add.at(normals, tris[:, 0], fn)
    np.add.at(normals, tris[:, 1], fn)
    np.add.at(normals, tris[:, 2], fn)
    lens = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = np.where(lens > 1e-12, normals / np.maximum(lens, 1e-12), np.array([0.0, 1.0, 0.0]))
    return normals


def _average_normals(normals: np.ndarray, ids: Iterable[int]) -> None:
    arr = list(ids)
    avg = normals[arr].sum(axis=0)
    ln = float(np.linalg.norm(avg))
    if ln > 1e-12:
        normals[arr] = avg / ln


def grid(
    mat: str,
    n: int,
    m: int,
    pos_fn: Callable,
    col,
    *,
    seam: bool = False,
    loop: bool = False,
    poles: bool = False,
    caps: bool = False,
    reverse: bool = False,
    uv_fn: Callable | None = None,
    skip_fn: Callable | None = None,
) -> None:
    """Build a structured (n+1)x(m+1) parametric surface with seam/pole smoothing."""
    W = n + 1
    L = W * (m + 1)
    p = np.zeros((L, 3), dtype=np.float64)
    c = np.zeros((L, 3), dtype=np.float64)
    uv = np.zeros((L, 2), dtype=np.float64) if uv_fn is not None else None
    col_fn = col if callable(col) else (lambda u, v, q, i, j: col)
    ix: list[int] = []

    k = 0
    for j in range(m + 1):
        v = j / m
        for i in range(n + 1):
            u = i / n
            q = pos_fn(u, v, i, j)
            p[k] = (q[0], _CANVAS_HEIGHT - q[1], q[2])
            c[k] = rgb(col_fn(u, v, q, i, j))
            if uv is not None:
                uv[k] = uv_fn(u, v, i, j)
            if i < n and j < m and (skip_fn is None or not skip_fn(i, j)):
                a = k
                b = k + 1
                d = k + W
                e = d + 1
                if reverse:
                    ix.extend((a, b, d, d, b, e))
                else:
                    ix.extend((a, d, b, d, e, b))
            k += 1

    idx = np.asarray(ix, dtype=np.int32)
    if len(idx) == 0:
        return
    normals = _compute_vertex_normals(p, idx)

    if seam:
        for j in range(m + 1):
            _average_normals(normals, (j * W, j * W + n))
    if loop:
        for i in range(W):
            _average_normals(normals, (i, m * W + i))
    if poles:
        for j in (0, m):
            _average_normals(normals, range(j * W, j * W + W))

    if caps:
        for j in (0, m):
            start = j * W
            ring_p = p[start : start + n]
            ring_c = c[start : start + n]
            cap_p = np.vstack([ring_p, ring_p.mean(axis=0, keepdims=True)])
            cap_c = np.vstack([ring_c, ring_c.mean(axis=0, keepdims=True)])
            fan: list[int] = []
            acc = np.zeros(3, dtype=np.float64)
            flip_cap = (j == 0) != bool(reverse)
            for i in range(n):
                a, b = (i, (i + 1) % n) if flip_cap else ((i + 1) % n, i)
                fan.extend((n, a, b))
                acc += np.cross(cap_p[a] - cap_p[n], cap_p[b] - cap_p[n])
            cn = norm(acc)
            cap_n = np.tile(cn, (n + 1, 1))
            cap_uv = np.zeros((n + 1, 2), dtype=np.float64) if uv is not None else None
            OBJECTS.append(
                {
                    "section": _SECTION,
                    "mat": mat,
                    "p": cap_p,
                    "c": cap_c,
                    "n": cap_n,
                    "uv": cap_uv,
                    "ix": np.asarray(fan, dtype=np.int32),
                }
            )

    OBJECTS.append(
        {
            "section": _SECTION,
            "mat": mat,
            "p": p,
            "c": c,
            "n": normals,
            "uv": uv,
            "ix": idx,
        }
    )


def ball(
    mat: str,
    center: Sequence[float],
    r: float | Sequence[float],
    col,
    n: int = 20,
    m: int = 14,
    axis: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None,
) -> None:
    if isinstance(r, (int, float)):
        w = h = d = float(r)
    else:
        w, h, d = float(r[0]), float(r[1]), float(r[2])
    ex, ey, ez = axis if axis is not None else (X, Y, Z)
    ctr = np.asarray(center, dtype=np.float64)

    def pos(u, v, i, j):
        a = u * TAU
        b = (v - 0.5) * PI
        return ctr + ex * (w * math.sin(a) * math.cos(b)) + ey * (h * math.sin(b)) + ez * (d * math.cos(a) * math.cos(b))

    grid(mat, n, m, pos, col, seam=True, poles=True)


def sections(
    mat: str,
    rows: Sequence[Sequence[float]],
    col,
    n: int = 32,
    m: int = 40,
    detail: Callable | None = None,
    caps: bool = True,
) -> None:
    """Loft elliptical cross-sections [y, x, z, half_width, half_depth]."""
    arr = np.asarray(rows, dtype=np.float64)
    start, end = float(arr[0, 0]), float(arr[-1, 0])

    def pos(u, v, i, j):
        q = at(arr, lerp(start, end, v))
        y, x, z, w, d = q[0], q[1], q[2], q[3], q[4]
        a = u * TAU
        p = np.array([x + w * math.sin(a), y, z + d * math.cos(a)], dtype=np.float64)
        return detail(a, v, p, q) if detail is not None else p

    grid(mat, n, m, pos, col, seam=True, caps=caps)


def frames(curve: Callable[[float], np.ndarray], m: int, ref=None, spin=0.0):
    """Parallel-transport Bishop frames along a 3D curve."""
    pts = [np.asarray(curve(j / m), dtype=np.float64) for j in range(m + 1)]
    basis = []
    b = None
    for j in range(m + 1):
        p = pts[j]
        p_prev = pts[max(0, j - 1)][:3]
        p_next = pts[min(m, j + 1)][:3]
        t = norm(p_next - p_prev)
        if b is None:
            b = np.asarray(ref, dtype=np.float64) if ref is not None else (X if abs(t[0]) < 0.84 else Z)
        if abs(float(np.dot(t, b))) > 0.9999:
            b = Y if abs(t[1]) < 0.9 else Z
        b = norm(b - t * float(np.dot(t, b)))
        front = np.cross(b, t)
        a = spin(j / m) if callable(spin) else float(spin) * (j / m)
        ex = b * math.cos(a) + front * math.sin(a)
        ez = front * math.cos(a) - b * math.sin(a)
        basis.append((p, ex, ez, t))
    return basis


def sweep(
    mat: str,
    path,
    col,
    *,
    r: float = 1.0,
    n: int = 12,
    m: int | None = None,
    ref=None,
    spin=0.0,
    loop: bool = False,
    caps: bool | None = None,
    radius_fn: Callable | None = None,
    detail_fn: Callable | None = None,
    with_uv: bool = False,
):
    """Sweep a circular/elliptical tube along a spline or callable curve."""
    if callable(path):
        func = path
        steps = m or 32
    else:
        pts = [list(p) for p in path]
        has_5 = any(len(p) >= 5 for p in pts)
        if has_5:
            pts = [p[:3] + [p[3], p[4] if len(p) > 4 else p[3]] for p in pts]
        func = lambda t: spline(pts, t)
        steps = m or max(8, (len(pts) - 1) * 5)

    basis = frames(func, steps, ref=ref, spin=spin)

    if loop:
        d0 = basis[0][0][:3] - basis[steps][0][:3]
        if float(np.dot(d0, d0)) < 0.002:
            delta = math.atan2(float(np.dot(basis[0][1], basis[steps][2])), float(np.dot(basis[0][1], basis[steps][1])))
            for i in range(1, steps):
                a = delta * i / steps
                p, ex, ez, t = basis[i]
                basis[i] = (p, ex * math.cos(a) + ez * math.sin(a), ez * math.cos(a) - ex * math.sin(a), t)
            basis[steps] = basis[0]

    def pos(u, v, i, j):
        p, ex, ez, _ = basis[j]
        rx = max(0.006, float(p[3]) if len(p) > 3 else float(r))
        rz = max(0.006, float(p[4]) if len(p) > 4 else rx)
        k = radius_fn(u * TAU, v) if radius_fn is not None else 1.0
        a = u * TAU
        q = p[:3] + ex * (math.sin(a) * rx * k) + ez * (math.cos(a) * rz * k)
        return detail_fn(q, u, v) if detail_fn is not None else q

    uv_fn = (lambda u, v, i, j: (u, v)) if (with_uv or mat == "hair") else None
    use_caps = (not loop) if caps is None else caps
    grid(mat, n, steps, pos, col, seam=True, loop=loop, caps=use_caps, uv_fn=uv_fn)
    return basis


def line(mat: str, path, r: float, col, n: int = 8, m: int | None = None, ref=None, with_uv: bool = False):
    return sweep(mat, path, col, r=r, n=n, m=m, ref=ref, with_uv=with_uv)


def torus(mat: str, center, axis_a, axis_b, w: float, d: float, r: float, col, m: int = 36, n: int = 8):
    ctr = np.asarray(center, dtype=np.float64)
    aa = np.asarray(axis_a, dtype=np.float64)
    ab = np.asarray(axis_b, dtype=np.float64)
    return sweep(
        mat,
        lambda t: ctr + aa * (w * math.sin(TAU * t)) + ab * (d * math.cos(TAU * t)),
        col,
        r=r,
        n=n,
        m=m,
        loop=True,
    )


def band(mat: str, y: float, x: float, z: float, w: float, d: float, h: float, col, tilt: float = 0.0, n: int = 40):
    def pos(u, v, i, j):
        a = TAU * u
        k = 0.6 * math.sin(PI * v)
        return (x + (w + k) * math.sin(a), y + (v - 0.5) * h + tilt * math.sin(a), z + (d + k) * math.cos(a))

    grid(mat, n, 6, pos, col, seam=True)
