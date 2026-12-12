r"""
Local HTTP preview server for Codex 3D Kit (fixes Windows .js MIME type for ES modules).

Usage:
  D:\Tools\venv\Scripts\python.exe -I src\serve.py [port]
"""

from __future__ import annotations

import functools
import http.server
import socketserver
import sys
from pathlib import Path


class _Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript; charset=utf-8",
        ".mjs": "text/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".glb": "model/gltf-binary",
    }


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    root = Path(__file__).resolve().parent.parent
    handler = functools.partial(_Handler, directory=str(root))
    with socketserver.TCPServer(("127.0.0.1", port), handler) as httpd:
        print(f"[serve] Open http://127.0.0.1:{port}/index.html (Ctrl+C to stop)")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
