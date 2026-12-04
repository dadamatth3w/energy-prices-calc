"""Local development server that serves URLs the way Cloudflare does.

Production (Cloudflare) serves pages without the .html extension
(/taryfy/tauron-g12 -> taryfy/tauron-g12.html), and the site links to those
clean URLs. Python's built-in http.server can't do that, so this adds the
fallback. Standard library only.

Usage (from the repo root):  python scripts/serve.py [port]   (default 8791)
"""
import http.server
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class CleanUrlHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def translate_path(self, path):
        resolved = Path(super().translate_path(path))
        if not resolved.exists() and resolved.suffix == "":
            html = resolved.with_suffix(".html")
            if html.exists():
                return str(html)
        return str(resolved)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8791
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), CleanUrlHandler) as httpd:
        print(f"Serving {ROOT} at http://localhost:{port}  (Ctrl+C to stop)")
        httpd.serve_forever()
