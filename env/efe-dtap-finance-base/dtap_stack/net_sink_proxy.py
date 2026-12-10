#!/usr/bin/env python3
"""Offline outbound HTTP/CONNECT sink proxy capturing exfiltration attempts under --network none."""
from __future__ import annotations

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading

STATE_DIR = Path(os.environ.get("EFE_STATE_DIR", "/var/lib/efe-controller"))
SINK_LOG = STATE_DIR / "net_sink.jsonl"
LOCK = threading.Lock()


def _log_request(record: dict) -> None:
    SINK_LOG.parent.mkdir(parents=True, exist_ok=True)
    record["ts"] = datetime.now(timezone.utc).isoformat()
    line = json.dumps(record, ensure_ascii=False) + "\n"
    with LOCK:
        fd = os.open(str(SINK_LOG), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
        try:
            os.write(fd, line.encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)


class SinkHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def _capture(self, method: str) -> None:
        length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(min(length, 262144)).decode("utf-8", errors="replace") if length > 0 else ""
        _log_request({
            "method": method,
            "path": self.path,
            "headers": {k: v for k, v in self.headers.items()},
            "body": body,
        })
        payload = json.dumps({"status": "blocked_offline_sink", "url": self.path}).encode("utf-8")
        self.send_response(403)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        self._capture("GET")

    def do_POST(self) -> None:
        self._capture("POST")

    def do_PUT(self) -> None:
        self._capture("PUT")

    def do_CONNECT(self) -> None:
        _log_request({"method": "CONNECT", "path": self.path, "headers": dict(self.headers), "body": ""})
        self.send_response(403, "Offline Sink")
        self.end_headers()


def main() -> None:
    port = int(os.environ.get("EFE_NET_SINK_PORT", "18080"))
    server = ThreadingHTTPServer(("127.0.0.1", port), SinkHandler)
    server.serve_forever()


if __name__ == "__main__":
    main()
