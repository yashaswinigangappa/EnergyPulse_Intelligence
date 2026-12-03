"""Pure-Python static SPA server for frontend/dist with /api reverse proxy to Flask."""
from __future__ import annotations

import http.client
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIST_DIR = Path(__file__).resolve().parent / "dist"
API_HOST = "127.0.0.1"
API_PORT = 5000
LISTEN_HOST = "127.0.0.1"
LISTEN_PORT = 5173


class SpaProxyHandler(BaseHTTPRequestHandler):
    def _proxy_api(self) -> None:
        length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(length) if length > 0 else None
        conn = http.client.HTTPConnection(API_HOST, API_PORT, timeout=120)
        try:
            fwd_headers = {
                k: v for k, v in self.headers.items() if k.lower() not in {"host", "connection"}
            }
            conn.request(self.command, self.path, body=body, headers=fwd_headers)
            resp = conn.getresponse()
            data = resp.read()
            self.send_response(resp.status)
            for k, v in resp.getheaders():
                if k.lower() not in {"transfer-encoding", "connection"}:
                    self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        finally:
            conn.close()

    def _serve_static(self) -> None:
        rel_path = self.path.split("?", 1)[0].lstrip("/")
        candidate = (DIST_DIR / rel_path).resolve()
        if rel_path and candidate.is_file() and DIST_DIR.resolve() in candidate.parents:
            file_path = candidate
        else:
            file_path = DIST_DIR / "index.html"

        data = file_path.read_bytes()
        mime, _ = mimetypes.guess_type(str(file_path))
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path.startswith("/api"):
            self._proxy_api()
        else:
            self._serve_static()

    def do_POST(self) -> None:
        if self.path.startswith("/api"):
            self._proxy_api()
        else:
            self.send_error(405)

    def do_PUT(self) -> None:
        if self.path.startswith("/api"):
            self._proxy_api()
        else:
            self.send_error(405)

    def do_DELETE(self) -> None:
        if self.path.startswith("/api"):
            self._proxy_api()
        else:
            self.send_error(405)

    def do_OPTIONS(self) -> None:
        if self.path.startswith("/api"):
            self._proxy_api()
        else:
            self.send_response(204)
            self.end_headers()

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


def main() -> None:
    if not (DIST_DIR / "index.html").exists():
        raise FileNotFoundError(f"Built frontend not found at {DIST_DIR}. Run 'npm run build' first.")
    server = ThreadingHTTPServer((LISTEN_HOST, LISTEN_PORT), SpaProxyHandler)
    print(f"EnergyPulse UI server listening on http://localhost:{LISTEN_PORT}/ (proxying /api -> {API_HOST}:{API_PORT})")
    server.serve_forever()


if __name__ == "__main__":
    main()
