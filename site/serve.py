"""Local static server for the built site with the same clean-URL fallback as the Caddyfile
(/posts -> posts.html, unknown -> 404.html). Usage: python3 site/serve.py [port]"""
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "dist"


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        p = Path(super().translate_path(path))
        if p.is_dir() and (p / "index.html").exists():
            return str(p / "index.html")
        if not p.exists() and p.with_suffix(".html").exists():
            return str(p.with_suffix(".html"))
        if not p.exists():
            return str(ROOT / "404.html")
        return str(p)

    def send_head(self):
        # Serve 404.html with a real 404 status, as Caddy's try_files fallback does.
        if self.translate_path(self.path).endswith("404.html") and not self.path.startswith("/404"):
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            return open(ROOT / "404.html", "rb")
        return super().send_head()

    def log_message(self, *a):
        pass


port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=str(ROOT))).serve_forever()
