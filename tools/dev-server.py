#!/usr/bin/env python3
"""Local preview server that mimics the nginx setup: clean URLs (/families ->
families.html) and /api/intake/* proxied to the intake backend.

Usage: python3 tools/dev-server.py [port] [backend_port]   (defaults 8799, 8797)
"""
import http.server
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8799
BACKEND = f"http://127.0.0.1:{int(sys.argv[2]) if len(sys.argv) > 2 else 8797}"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, *a):
        pass

    def _proxy(self):
        length = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(length) if length else None
        req = urllib.request.Request(BACKEND + self.path, data=data, method=self.command)
        for h in ("Content-Type", "Origin"):
            if self.headers.get(h):
                req.add_header(h, self.headers[h])
        req.add_header("X-Real-IP", self.client_address[0])
        try:
            with urllib.request.urlopen(req, timeout=70) as r:
                status, body, ctype = r.status, r.read(), r.headers.get("Content-Type", "application/json")
        except urllib.error.HTTPError as e:
            status, body, ctype = e.code, e.read(), e.headers.get("Content-Type", "application/json")
        except Exception:
            status, body, ctype = 502, b'{"code":"backend_down"}', "application/json"
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path.startswith("/api/intake/"):
            return self._proxy()
        self.send_error(405)

    def do_GET(self):
        if self.path.startswith("/api/intake/"):
            return self._proxy()
        clean = self.path.split("?")[0]
        if not Path(str(ROOT) + clean).exists() and Path(str(ROOT) + clean + ".html").is_file():
            self.path = clean + ".html" + (self.path[len(clean):])
        return super().do_GET()

    def send_error(self, code, message=None, explain=None):
        if code == 404 and (ROOT / "404.html").is_file():
            body = (ROOT / "404.html").read_bytes()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().send_error(code, message, explain)


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
