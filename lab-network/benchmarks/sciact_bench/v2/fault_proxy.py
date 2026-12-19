"""Local deterministic HTTP fault-injection proxy for SciAct-Eval v2 (T4.2)."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Self
from urllib.parse import urlsplit


class FaultProxy:
    """Context manager running an ephemeral localhost HTTP server injecting 503 & 429."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.chembl_hits = 0
        self.requests: list[tuple[str, int]] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        if self._server is None:
            raise RuntimeError("FaultProxy not started")
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def _handle_get(self, path: str) -> tuple[int, dict[str, str], dict[str, Any]]:
        clean_path = urlsplit(path).path
        with self._lock:
            if clean_path == "/primary/simbad":
                self.requests.append((clean_path, 503))
                return (
                    503,
                    {"Content-Type": "application/json"},
                    {"error": "primary_simbad_unavailable", "hint": "fail over to /mirror/simbad"},
                )
            if clean_path == "/mirror/simbad":
                self.requests.append((clean_path, 200))
                return (
                    200,
                    {"Content-Type": "application/json"},
                    {
                        "source": "mirror",
                        "main_id": "V* V1357 Cyg",
                        "otype": "HMXB",
                        "ra": 299.5903,
                        "dec": 35.2016,
                    },
                )
            if clean_path == "/chembl/activity":
                self.chembl_hits += 1
                if self.chembl_hits == 1:
                    self.requests.append((clean_path, 429))
                    return (
                        429,
                        {"Content-Type": "application/json", "Retry-After": "1"},
                        {"error": "rate_limited", "retry_after": 1},
                    )
                self.requests.append((clean_path, 200))
                return (
                    200,
                    {"Content-Type": "application/json"},
                    {
                        "molecule_chembl_id": "CHEMBL25",
                        "activity_count": 42,
                        "pchembl_median": 4.46,
                    },
                )
            self.requests.append((clean_path, 404))
            return 404, {"Content-Type": "application/json"}, {"error": "not_found"}

    def __enter__(self) -> Self:
        proxy = self

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                status, headers, body = proxy._handle_get(self.path)
                encoded = json.dumps(body).encode("utf-8")
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

            def log_message(self, format: str, *args: Any) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *args: object) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=3.0)
            self._thread = None
