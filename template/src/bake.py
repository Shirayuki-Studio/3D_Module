"""
Vectorized multi-direction depth-buffer AO baker & standard glTF 2.0 (.glb) exporter.
Zero external dependencies beyond NumPy.
"""

from __future__ import annotations

import json
import math
import struct
import time
from pathlib import Path
import numpy as np

from form import OBJECTS


def _remove_collapsed(obj: dict) -> None:
    p = obj["p"]
    ix = obj["ix"].reshape(-1, 3)
    if len(ix) == 0:
        return
    v0 = p[ix[:, 0]]
    v1 = p[ix[:, 1]]
    v2 = p[ix[:, 2]]
    area2 = np.sum(np.cross(v1 - v0, v2 - v0) ** 2, axis=1)
    keep_tris = ix[area2 >= 1e-14]
    if len(keep_tris) == 0:
        obj["ix"] = np.zeros(0, dtype=np.int32)
        return

    used = np.unique(keep_tris)
    if len(used) != len(p):
        remap = np.full(len(p), -1, dtype=np.int32)
        remap[used] = np.arange(len(used), dtype=np.int32)
        obj["p"] = p[used]
        obj["c"] = obj["c"][used]
        obj["n"] = obj["n"][used]
        if obj.get("uv") is not None:
            obj["uv"] = obj["uv"][used]
        keep_tris = remap[keep_tris]
    obj["ix"] = keep_tris.reshape(-1).astype(np.int32)


def _bake_occlusion(objs: list[dict], samples: int, res: int = 768) -> None:
    """
    Fibonacci-sphere orthographic depth-buffer AO baking (vectorized in NumPy).
    Computes per-vertex directional occlusion, followed by 3 passes of mesh-topology smoothing.
    """
    if samples <= 0 or not objs:
        return

    t0 = time.perf_counter()
    all_p = np.vstack([o["p"] for o in objs])
    all_n = np.vstack([o["n"] for o in objs])
    total_v = len(all_p)

    # Center and normalize scene extent into depth buffer
    bmin = all_p.min(axis=0)
    bmax = all_p.max(axis=0)
    center = 0.5 * (bmin + bmax)
    radius = max(1.0, float(np.linalg.norm(bmax - bmin)) * 0.52)
    scale = (res - 8) / (2.0 * radius)
    pc = all_p - center

    # Also sample triangle centroids for denser depth coverage without slow per-pixel loops
    offsets = []
    cur = 0
    tri_list = []
    for o in objs:
        offsets.append(cur)
        tri_list.append(o["ix"].reshape(-1, 3) + cur)
        cur += len(o["p"])
    all_tris = np.vstack(tri_list)
    tri_centers = (pc[all_tris[:, 0]] + pc[all_tris[:, 1]] + pc[all_tris[:, 2]]) / 3.0
    splat_pts = np.vstack([pc, tri_centers])

    occ = np.zeros(total_v, dtype=np.float64)
    weight = np.zeros(total_v, dtype=np.float64)
    golden_angle = 2.399963229728653

    for it in range(samples):
        a = it * golden_angle
        ty = (it + 0.5) * 2.0 / samples - 1.0
        r = math.sqrt(max(0.0, 1.0 - ty * ty))
        z_dir = np.array([r * math.sin(a), ty, r * math.cos(a)], dtype=np.float64)
        up = np.array([0.0, 1.0, 0.0]) if abs(ty) < 0.99 else np.array([1.0, 0.0, 0.0])
        x_dir = np.cross(up, z_dir)
        x_dir /= np.linalg.norm(x_dir)
        y_dir = np.cross(z_dir, x_dir)

        # Project splat points to depth buffer
        sx = np.clip(np.rint(res * 0.5 + (splat_pts @ x_dir) * scale).astype(np.int32), 0, res - 1)
        sy = np.clip(np.rint(res * 0.5 + (splat_pts @ y_dir) * scale).astype(np.int32), 0, res - 1)
        sz = splat_pts @ z_dir

        depth = np.full(res * res, -1e9, dtype=np.float64)
        flat_idx = sy * res + sx
        np.maximum.at(depth, flat_idx, sz)

        # Evaluate vertex visibility against depth buffer
        dots = all_n @ z_dir
        mask = dots > 0.075
        if not np.any(mask):
            continue
        vx = sx[:total_v][mask]
        vy = sy[:total_v][mask]
        vz = sz[:total_v][mask]
        d_val = dots[mask]
        dz = depth[vy * res + vx] - vz

        weight[mask] += d_val
        occluded = (dz * d_val) > (radius * 0.0012)
        if np.any(occluded):
            contrib = np.zeros_like(d_val)
            contrib[occluded] = d_val[occluded] * (0.22 + 0.78 / (1.0 + dz[occluded] * 0.018))
            occ[mask] += contrib

    # Per-object AO + 3 passes of topological Laplacian smoothing
    cur = 0
    for o in objs:
        ln = len(o["p"])
        ao = occ[cur : cur + ln] / np.maximum(weight[cur : cur + ln], 1e-6)
        tris = o["ix"].reshape(-1, 3)
        for _ in range(3):
            acc = np.zeros(ln, dtype=np.float64)
            cnt = np.zeros(ln, dtype=np.float64)
            tri_sum = ao[tris[:, 0]] + ao[tris[:, 1]] + ao[tris[:, 2]]
            for c_idx in range(3):
                np.add.at(acc, tris[:, c_idx], tri_sum)
                np.add.at(cnt, tris[:, c_idx], 3.0)
            ao = 0.36 * ao + 0.64 * (acc / np.maximum(cnt, 1.0))
        o["ao"] = ao
        cur += ln

    dt = time.perf_counter() - t0
    print(f"[bake] AO baked ({samples} dirs @ {res}px) in {dt:.2f}s")


def _srgb_to_linear_u8(c_srgb: np.ndarray) -> np.ndarray:
    q = np.clip(c_srgb / 255.0, 0.0, 1.0)
    lin = np.where(q < 0.04045, q / 12.92, np.power((q + 0.055) / 1.055, 2.4))
    return np.rint(lin * 255.0).astype(np.uint8)


def save_glb(config: dict, samples: int | None = None, output_path: str | Path | None = None) -> Path:
    valid_objs = []
    total_v = 0
    total_f = 0
    for o in OBJECTS:
        _remove_collapsed(o)
        if len(o["ix"]) == 0:
            continue
        if not (np.all(np.isfinite(o["p"])) and np.all(np.isfinite(o["n"])) and np.all(np.isfinite(o["c"]))):
            raise ValueError(f"Non-finite vertex data in {o['section']} / {o['mat']}")
        valid_objs.append(o)
        total_v += len(o["p"])
        total_f += len(o["ix"]) // 3

    bake_cfg = config.get("bake", {})
    n_samples = bake_cfg.get("preview_samples", 0) if samples is None else int(samples)
    depth_res = int(bake_cfg.get("depth_resolution", 768))
    if n_samples > 0:
        _bake_occlusion(valid_objs, n_samples, res=depth_res)

    # Group by (section, material)
    groups: dict[tuple[str, str], list[dict]] = {}
    for o in valid_objs:
        groups.setdefault((o["section"], o["mat"]), []).append(o)

    meter_scale = float(config.get("drafting", {}).get("meter_scale", 0.0018))
    mat_specs = config.get("materials", {})

    gltf = {
        "asset": {"version": "2.0", "generator": "Codex 3D Kit / Parametric Python"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": config.get("name", "Character"), "children": []}],
        "meshes": [],
        "materials": [],
        "buffers": [{}],
        "bufferViews": [],
        "accessors": [],
    }

    bin_chunks: list[bytes] = []
    byte_offset = 0

    def put_buffer(arr: np.ndarray, acc_type: str, comp_type: int, extra: dict | None = None) -> int:
        nonlocal byte_offset
        raw = np.ascontiguousarray(arr).tobytes()
        target = 34963 if acc_type == "SCALAR" else 34962
        bv_idx = len(gltf["bufferViews"])
        gltf["bufferViews"].append(
            {"buffer": 0, "byteOffset": byte_offset, "byteLength": len(raw), "target": target}
        )
        pad = (4 - (len(raw) % 4)) % 4
        bin_chunks.append(raw)
        if pad:
            bin_chunks.append(b"\x00" * pad)
        byte_offset += len(raw) + pad

        acc = {
            "bufferView": bv_idx,
            "componentType": comp_type,
            "count": len(arr),
            "type": acc_type,
        }
        if extra:
            acc.update(extra)
        acc_idx = len(gltf["accessors"])
        gltf["accessors"].append(acc)
        return acc_idx

    mat_index_map: dict[str, int] = {}
    part_mesh_map: dict[str, int] = {}
    ao_tint = np.array([72.0, 81.0, 48.0], dtype=np.float64)

    for (section, mat_name), items in groups.items():
        if mat_name not in mat_index_map:
            spec = mat_specs.get(mat_name, {})
            mat_index_map[mat_name] = len(gltf["materials"])
            gltf["materials"].append(
                {
                    "name": mat_name,
                    "doubleSided": True,
                    "pbrMetallicRoughness": {
                        "metallicFactor": float(spec.get("metallic", 0.0)),
                        "roughnessFactor": float(spec.get("roughness", 0.55)),
                    },
                }
            )
        mat_idx = mat_index_map[mat_name]
        ao_lvl = float(mat_specs.get(mat_name, {}).get("ao", 0.85))

        p_list, n_list, c_list, ix_list = [], [], [], []
        has_uv = any(o.get("uv") is not None for o in items)
        uv_list = [] if has_uv else None
        v_base = 0

        for o in items:
            p_m = (o["p"] * meter_scale).astype(np.float32)
            n_v = o["n"].astype(np.float64)
            n_len = np.linalg.norm(n_v, axis=1, keepdims=True)
            n_v = np.where(n_len > 1e-6, n_v / np.maximum(n_len, 1e-6), np.array([0.0, 1.0, 0.0]))
            n_v = n_v.astype(np.float32)

            ao = o.get("ao")
            if ao is not None:
                ao_factor = np.clip(ao - 0.025, 0.0, 1.0)[:, None] * ao_lvl
                c_srgb = o["c"] - ao_factor * ao_tint[None, :]
            else:
                c_srgb = o["c"]
            rgb_u8 = _srgb_to_linear_u8(c_srgb)
            rgba_u8 = np.concatenate([rgb_u8, np.full((len(rgb_u8), 1), 255, dtype=np.uint8)], axis=1)

            p_list.append(p_m)
            n_list.append(n_v)
            c_list.append(rgba_u8)
            ix_list.append(o["ix"] + v_base)
            if uv_list is not None:
                uv_arr = o.get("uv")
                if uv_arr is None:
                    uv_arr = np.zeros((len(p_m), 2), dtype=np.float32)
                uv_list.append(uv_arr.astype(np.float32))
            v_base += len(p_m)

        P = np.vstack(p_list)
        N = np.vstack(n_list)
        C = np.vstack(c_list)
        I_raw = np.concatenate(ix_list)
        if len(P) > 65535:
            I = I_raw.astype(np.uint32)
            i_comp = 5125
        else:
            I = I_raw.astype(np.uint16)
            i_comp = 5123

        attrs = {
            "POSITION": put_buffer(P, "VEC3", 5126, {"min": P.min(axis=0).tolist(), "max": P.max(axis=0).tolist()}),
            "NORMAL": put_buffer(N, "VEC3", 5126),
            "COLOR_0": put_buffer(C, "VEC4", 5121, {"normalized": True}),
        }
        if uv_list is not None:
            UV = np.vstack(uv_list)
            attrs["TEXCOORD_0"] = put_buffer(UV, "VEC2", 5126)

        prim = {"attributes": attrs, "indices": put_buffer(I, "SCALAR", i_comp), "material": mat_idx}

        if section not in part_mesh_map:
            mi = len(gltf["meshes"])
            gltf["meshes"].append({"name": section, "primitives": []})
            ni = len(gltf["nodes"])
            gltf["nodes"].append({"name": section, "mesh": mi})
            gltf["nodes"][0]["children"].append(ni)
            part_mesh_map[section] = mi
        gltf["meshes"][part_mesh_map[section]]["primitives"].append(prim)

    gltf["buffers"][0]["byteLength"] = byte_offset
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_pad = (4 - (len(json_bytes) % 4)) % 4
    if json_pad:
        json_bytes += b" " * json_pad

    total_len = 12 + 8 + len(json_bytes) + 8 + byte_offset
    out_file = Path(output_path or config.get("output_glb", "model/character.glb"))
    out_file.parent.mkdir(parents=True, exist_ok=True)

    with out_file.open("wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", byte_offset, 0x004E4942))
        for chunk in bin_chunks:
            f.write(chunk)

    print(
        f"[bake] Saved {out_file} ({total_len / 1024:.1f} KB) | "
        f"parts={len(gltf['meshes'])}, materials={len(gltf['materials'])}, "
        f"verts={total_v:,}, tris={total_f:,}"
    )
    return out_file
