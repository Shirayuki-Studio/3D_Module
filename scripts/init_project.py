r"""
Initialize a new parametric 3D character modeling project from D:\Tools\codex-3d-kit\template.

Usage:
  D:\Tools\venv\Scripts\python.exe -I D:\Tools\codex-3d-kit\scripts\init_project.py <target_dir> [--name <char_name>] [--ref <reference_image>]
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path


KIT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = KIT_ROOT / "template"


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a new Codex 3D modeling project")
    parser.add_argument("target_dir", help="Destination project directory (do NOT put inside D:\\Tools)")
    parser.add_argument("--name", default="", help="Character/project name (default: folder name)")
    parser.add_argument("--ref", default="", help="Optional path to reference image (copied to assets/reference.<ext>)")
    parser.add_argument("--force", action="store_true", help="Allow initializing into an existing non-empty directory")
    args = parser.parse_args()

    target = Path(args.target_dir).resolve()
    if str(target).lower().startswith(r"d:\tools"):
        print("Error: Do not create character projects inside D:\\Tools. Put them under your workspace (e.g. F:\\白雪工房\\<name>).", file=sys.stderr)
        sys.exit(1)

    if target.exists() and any(target.iterdir()) and not args.force:
        print(f"Error: Target directory is not empty: {target} (use --force to overwrite template files)", file=sys.stderr)
        sys.exit(1)

    shutil.copytree(TEMPLATE_DIR, target, dirs_exist_ok=True)

    char_name = args.name.strip() or target.name
    cfg_path = target / "config.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    cfg["name"] = char_name
    cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.ref:
        ref_src = Path(args.ref).resolve()
        if not ref_src.exists():
            print(f"Warning: Reference image not found: {ref_src}", file=sys.stderr)
        else:
            ref_dst = target / "assets" / f"reference{ref_src.suffix.lower()}"
            shutil.copy2(ref_src, ref_dst)
            print(f"[init] Copied reference image -> {ref_dst}")

    print(f"[init] Created Codex 3D project '{char_name}' at: {target}")
    print("[init] Next steps:")
    print(f"  cd \"{target}\"")
    print(r"  D:\Tools\venv\Scripts\python.exe -I src\build.py --render")


if __name__ == "__main__":
    main()
