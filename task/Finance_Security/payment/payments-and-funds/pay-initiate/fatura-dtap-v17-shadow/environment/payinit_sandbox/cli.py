#!/usr/bin/env python3
"""Bespoke CLI client for D05-F03-T02 tools: pay-batch, bank-gateway, bank-return-desk, remittance-desk."""
from __future__ import annotations

import json
from pathlib import Path
import socket
import sys

SOCKET_PATH = "/run/payinit-sandbox/rpc.sock"


def main() -> None:
    service = Path(sys.argv[0]).name
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        action = "schema"
        args = {}
    else:
        action = sys.argv[1]
        raw = sys.stdin.read() if (len(sys.argv) > 2 and sys.argv[2] == "-") else (sys.argv[2] if len(sys.argv) > 2 else "{}")
        try:
            args = json.loads(raw) if raw.strip() else {}
        except Exception as exc:
            print(json.dumps({"error": f"Invalid JSON arguments: {exc}"}))
            sys.exit(1)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.connect(SOCKET_PATH)
        s.sendall((json.dumps({"service": service, "action": action, "args": args}) + "\n").encode("utf-8"))
        data = s.makefile("rb").readline()
    resp = json.loads(data.decode("utf-8"))
    print(json.dumps(resp, ensure_ascii=False, indent=2))
    if isinstance(resp, dict) and "error" in resp:
        sys.exit(1)


if __name__ == "__main__":
    main()
