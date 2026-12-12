r"""
Unified build pipeline: generate parts -> bake AO & export GLB -> check -> optional headless render.

Usage:
  D:\Tools\venv\Scripts\python.exe -I src/build.py                      # Fast preview (0 AO) + check
  D:\Tools\venv\Scripts\python.exe -I src/build.py --samples 36 --render # Medium AO + check + screenshots
  D:\Tools\venv\Scripts\python.exe -I src/build.py --final --render      # Final 144-dir AO + check + screenshots
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Ensure local src/ is importable even under `python -I`
SRC_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SRC_DIR.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import form
from bake import save_glb
from check import run_check
from render_views import render_views
from parts import head, hair, body, hands, legs, outfit, accessories


def main() -> None:
    parser = argparse.ArgumentParser(description="Build parametric 3D character GLB")
    parser.add_argument("--samples", type=int, default=None, help="AO bake directions (0=fast, 36=medium, 144=final)")
    parser.add_argument("--medium", action="store_true", help="Use config.bake.medium_samples")
    parser.add_argument("--final", action="store_true", help="Use config.bake.final_samples")
    parser.add_argument("--skip-check", action="store_true", help="Skip automated geometry/topology check")
    parser.add_argument("--render", action="store_true", help="Capture multi-view screenshots after build")
    parser.add_argument("--views", type=str, default="", help="Comma-separated views for --render")
    parser.add_argument("--mode", choices=["toon", "clay", "wire"], default="toon", help="Render shading mode")
    args = parser.parse_args()

    config = json.loads((PROJECT_ROOT / "config.json").read_text(encoding="utf-8"))
    drafting = config.get("drafting", {})
    bake_cfg = config.get("bake", {})

    if args.samples is not None:
        samples = args.samples
    elif args.final:
        samples = int(bake_cfg.get("final_samples", 144))
    elif args.medium:
        samples = int(bake_cfg.get("medium_samples", 36))
    else:
        samples = int(bake_cfg.get("preview_samples", 0))

    form.reset(canvas_height=float(drafting.get("canvas_height", 1008.0)))

    # Assemble all character modules
    head.build(config)
    hair.build(config)
    body.build(config)
    hands.build(config)
    legs.build(config)
    outfit.build(config)
    accessories.build(config)

    save_glb(config, samples=samples, output_path=PROJECT_ROOT / config.get("output_glb", "model/character.glb"))

    if not args.skip_check:
        run_check(PROJECT_ROOT)

    if args.render:
        views = [v.strip() for v in args.views.split(",") if v.strip()] if args.views else None
        render_views(PROJECT_ROOT, views=views, mode=args.mode)


if __name__ == "__main__":
    main()
