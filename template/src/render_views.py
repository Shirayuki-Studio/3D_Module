r"""
Automated multi-view headless renderer for Codex visual inspection loop.
Starts an ephemeral local HTTP server, drives Chrome/Edge headless to capture
configured camera views from index.html, and saves PNGs into renders/.

Usage:
  D:\Tools\venv\Scripts\python.exe -I src/render_views.py
  D:\Tools\venv\Scripts\python.exe -I src/render_views.py --views front,side,back,face,turnaround
  D:\Tools\venv\Scripts\python.exe -I src/render_views.py --mode clay --size 1200x1200
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import socketserver
import subprocess
import sys
import threading
from pathlib import Path


BROWSER_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_browser() -> str:
    for p in BROWSER_CANDIDATES:
        if Path(p).exists():
            return p
    raise FileNotFoundError("Neither Chrome nor Edge was found in standard Windows paths.")


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript; charset=utf-8",
        ".mjs": "text/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".glb": "model/gltf-binary",
    }

    def log_message(self, format, *args):
        pass


def render_views(
    project_root: Path,
    views: list[str] | None = None,
    mode: str = "toon",
    width: int = 1024,
    height: int = 1024,
    virtual_time_ms: int = 3500,
) -> list[Path]:
    config = json.loads((project_root / "config.json").read_text(encoding="utf-8"))
    all_views = list(config.get("views", {}).keys()) + ["turnaround"]
    selected = views if views else ["front", "side", "back", "face", "turnaround"]
    for v in selected:
        if v not in all_views:
            raise ValueError(f"Unknown view '{v}'. Available: {', '.join(all_views)}")

    browser = find_browser()
    out_dir = project_root / "renders"
    out_dir.mkdir(parents=True, exist_ok=True)

    handler = functools.partial(_QuietHandler, directory=str(project_root))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    saved: list[Path] = []
    try:
        for view in selected:
            vw = width * 2 if view == "turnaround" else width
            vh = int(height * 0.95) if view == "turnaround" else height
            out_png = out_dir / f"{view}.png"
            url = f"http://127.0.0.1:{port}/index.html?view={view}&mode={mode}&headless=1"
            cmd = [
                browser,
                "--headless=new",
                "--disable-gpu-sandbox",
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                f"--window-size={vw},{vh}",
                f"--virtual-time-budget={virtual_time_ms}",
                f"--screenshot={out_png}",
                url,
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if res.returncode != 0 or not out_png.exists():
                raise RuntimeError(f"Failed rendering '{view}': {res.stderr.strip()}")
            print(f"[render] Saved {out_png} ({vw}x{vh}, mode={mode})")
            saved.append(out_png)
    finally:
        httpd.shutdown()
        httpd.server_close()

    return saved


def main() -> None:
    parser = argparse.ArgumentParser(description="Render configured views to renders/*.png")
    parser.add_argument("--views", type=str, default="", help="Comma-separated view names (default: front,side,back,face,turnaround)")
    parser.add_argument("--mode", choices=["toon", "clay", "wire"], default="toon", help="Shading mode")
    parser.add_argument("--size", type=str, default="1024x1024", help="Base WxH resolution (turnaround uses 2*W)")
    parser.add_argument("--wait-ms", type=int, default=3500, help="Headless virtual time budget in ms")
    args = parser.parse_args()

    w_str, h_str = args.size.lower().split("x")
    views = [v.strip() for v in args.views.split(",") if v.strip()] if args.views else None
    root = Path(__file__).resolve().parent.parent
    render_views(root, views=views, mode=args.mode, width=int(w_str), height=int(h_str), virtual_time_ms=args.wait_ms)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[render] FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
