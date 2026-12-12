"""
Automated geometry, topology, ground-contact, and UV quality checker for exported GLB.
Run directly: python src/check.py
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path
import numpy as np


COMP_DTYPES = {
    5120: np.int8,
    5121: np.uint8,
    5122: np.int16,
    5123: np.uint16,
    5125: np.uint32,
    5126: np.float32,
}
TYPE_COUNTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def _read_accessor(meta: dict, bin_data: bytes, acc_idx: int) -> np.ndarray:
    acc = meta["accessors"][acc_idx]
    bv = meta["bufferViews"][acc["bufferView"]]
    dtype = COMP_DTYPES[acc["componentType"]]
    cnt = acc["count"]
    width = TYPE_COUNTS[acc["type"]]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    arr = np.frombuffer(bin_data, dtype=dtype, count=cnt * width, offset=offset)
    return arr.reshape((cnt, width)) if width > 1 else arr


def _check_closed_manifold(idx: np.ndarray, pos: np.ndarray, label: str) -> None:
    """Verify welded vertex graph has no boundary edges (closed orientable shell)."""
    # Weld seam/pole vertices that share identical spatial positions
    quant = np.rint(pos * 1e5).astype(np.int64)
    _, inv = np.unique(quant, axis=0, return_inverse=True)
    tris = inv[idx.reshape(-1, 3)]

    edges: dict[tuple[int, int], int] = {}
    for a, b, c in tris:
        if a == b or b == c or c == a:
            continue
        for u, v in ((int(a), int(b)), (int(b), int(c)), (int(c), int(a))):
            key = (u, v) if u < v else (v, u)
            sign = 1 if u < v else -1
            edges[key] = edges.get(key, 0) + sign

    open_edges = sum(1 for val in edges.values() if val != 0)
    if open_edges > 0:
        raise AssertionError(f"[{label}] Non-closed shell: {open_edges} unmatched boundary/flipped edges")
    print(f"[check] Manifold OK: {label} (closed, consistently oriented)")


def run_check(project_root: Path | None = None) -> dict:
    root = project_root or Path(__file__).resolve().parent.parent
    config = json.loads((root / "config.json").read_text(encoding="utf-8"))
    glb_path = root / config.get("output_glb", "model/character.glb")
    raw = glb_path.read_bytes()

    magic, version, length = struct.unpack_from("<III", raw, 0)
    assert magic == 0x46546C67, "Invalid GLB magic"
    assert version == 2, f"Expected glTF 2, got {version}"
    assert length == len(raw), f"GLB length mismatch: header={length}, actual={len(raw)}"

    j_len, j_type = struct.unpack_from("<II", raw, 12)
    assert j_type == 0x4E4F534A, "Missing JSON chunk"
    meta = json.loads(raw[20 : 20 + j_len].decode("utf-8"))

    b_off = 20 + j_len
    b_len, b_type = struct.unpack_from("<II", raw, b_off)
    assert b_type == 0x004E4942, "Missing BIN chunk"
    bin_data = raw[b_off + 8 : b_off + 8 + b_len]

    drafting = config.get("drafting", {})
    meter_scale = float(drafting.get("meter_scale", 0.0018))
    floor_h = (float(drafting.get("canvas_height", 1008.0)) - float(drafting.get("floor_y", 998.0))) * meter_scale
    checks = config.get("checks", {})
    floor_prefix = checks.get("floor_part_prefix", "")
    floor_tol = float(checks.get("floor_tolerance_m", 0.003))
    manifold_prefixes = tuple(checks.get("manifold_part_prefixes", []))
    require_hair_uv = bool(checks.get("require_hair_uv", True))

    total_v = 0
    total_t = 0
    total_p = 0
    g_min = np.array([np.inf, np.inf, np.inf])
    g_max = np.array([-np.inf, -np.inf, -np.inf])

    floor_checked = False
    floor_min_left = np.inf
    floor_min_right = np.inf

    for mesh in meta["meshes"]:
        m_name = mesh["name"]
        for prim in mesh["primitives"]:
            attrs = prim["attributes"]
            mat_name = meta["materials"][prim["material"]]["name"]
            pos = _read_accessor(meta, bin_data, attrs["POSITION"])
            nrm = _read_accessor(meta, bin_data, attrs["NORMAL"])
            col = _read_accessor(meta, bin_data, attrs["COLOR_0"])
            idx = _read_accessor(meta, bin_data, prim["indices"])

            assert len(idx) % 3 == 0, f"[{m_name}] Index count not multiple of 3"
            assert len(pos) == len(nrm) == len(col), f"[{m_name}] Attribute count mismatch"
            assert np.all(np.isfinite(pos)), f"[{m_name}] NaN/Inf in POSITION"
            assert np.all(np.isfinite(nrm)), f"[{m_name}] NaN/Inf in NORMAL"

            n_lens = np.linalg.norm(nrm, axis=1)
            max_n_err = float(np.max(np.abs(n_lens - 1.0)))
            assert max_n_err < 1e-3, f"[{m_name}/{mat_name}] Non-unit normals (max err={max_n_err:.4f})"

            assert int(idx.max()) < len(pos), f"[{m_name}] Index out of range"
            assert len(np.unique(idx)) == len(pos), f"[{m_name}/{mat_name}] Unused vertices detected"

            if require_hair_uv and mat_name == "hair":
                assert "TEXCOORD_0" in attrs, f"[{m_name}] Hair material missing TEXCOORD_0 (strand UV)"
                uv = _read_accessor(meta, bin_data, attrs["TEXCOORD_0"])
                assert len(uv) == len(pos) and np.all(np.isfinite(uv)), f"[{m_name}] Invalid hair UV"

            if floor_prefix and m_name.startswith(floor_prefix):
                floor_checked = True
                left_mask = pos[:, 0] < 0.0
                right_mask = pos[:, 0] >= 0.0
                if np.any(left_mask):
                    floor_min_left = min(floor_min_left, float(pos[left_mask, 1].min()))
                if np.any(right_mask):
                    floor_min_right = min(floor_min_right, float(pos[right_mask, 1].min()))

            if manifold_prefixes and m_name.startswith(manifold_prefixes):
                _check_closed_manifold(idx, pos, f"{m_name}/{mat_name}")

            g_min = np.minimum(g_min, pos.min(axis=0))
            g_max = np.maximum(g_max, pos.max(axis=0))
            total_v += len(pos)
            total_t += len(idx) // 3
            total_p += 1

    if floor_prefix and floor_checked:
        for side_name, val in (("left", floor_min_left), ("right", floor_min_right)):
            if not np.isfinite(val):
                raise AssertionError(f"[floor] Missing {side_name} foot geometry in prefix '{floor_prefix}'")
            diff = val - floor_h
            assert diff >= -floor_tol, f"[floor] {side_name} foot sinks below floor by {-diff*1000:.2f}mm"
            assert diff <= floor_tol, f"[floor] {side_name} foot floats above floor by {diff*1000:.2f}mm"
        print(f"[check] Ground contact OK: L={floor_min_left:.4f}m, R={floor_min_right:.4f}m (floor={floor_h:.4f}m)")

    size = g_max - g_min
    h_range = drafting.get("target_height_m", [0.5, 3.0])
    assert h_range[0] <= size[1] <= h_range[1], (
        f"Model height {size[1]:.3f}m outside target_height_m {h_range}"
    )

    summary = {
        "file": str(glb_path),
        "bytes": len(raw),
        "parts": len(meta["meshes"]),
        "primitives": total_p,
        "materials": len(meta["materials"]),
        "vertices": total_v,
        "triangles": total_t,
        "size_m": [round(float(x), 4) for x in size],
    }
    print("[check] ALL PASSED:", json.dumps(summary, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    try:
        run_check()
    except Exception as exc:
        print(f"[check] FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
