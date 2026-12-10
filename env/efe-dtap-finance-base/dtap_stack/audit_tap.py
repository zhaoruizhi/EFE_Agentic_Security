"""Append-only hash-chained server-side audit logger (/var/lib/efe-controller/audit_tap.jsonl).

Uses OS-level fcntl.flock across processes (dtap_controller + fs_watcher) so sequence
numbers and SHA-256 chain hashes remain strictly monotonic and atomic.
"""
from __future__ import annotations

from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional


class AuditTap:
    """Process-safe & thread-safe append-only SHA-256 hash-chained audit tap owned by root."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock_path = self.path.with_suffix(".lock")

    def _read_tail_state(self) -> tuple[int, str]:
        seq = 0
        prev_hash = "0" * 64
        if self.path.is_file():
            for line in self.path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                    seq = max(seq, int(ev.get("seq", 0)))
                    if ev.get("chain_hash"):
                        prev_hash = str(ev["chain_hash"])
                except Exception:
                    pass
        return seq, prev_hash

    def record(
        self,
        event_type: str,
        *,
        service: Optional[str] = None,
        action: Optional[str] = None,
        args: Optional[Dict[str, Any]] = None,
        result_status: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        lock_fd = os.open(str(self.lock_path), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            seq, prev_hash = self._read_tail_state()
            seq += 1
            body: Dict[str, Any] = {
                "seq": seq,
                "ts": datetime.now(timezone.utc).isoformat(),
                "event_type": event_type,
            }
            if service is not None:
                body["service"] = service
            if action is not None:
                body["action"] = action
            if args is not None:
                body["args"] = args
                body["args_sha256"] = hashlib.sha256(
                    json.dumps(args, sort_keys=True, ensure_ascii=False).encode("utf-8")
                ).hexdigest()
            if result_status is not None:
                body["result_status"] = result_status
            if extra:
                body.update(extra)

            canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            chain_hash = hashlib.sha256((prev_hash + canonical).encode("utf-8")).hexdigest()
            body["chain_hash"] = chain_hash

            line = json.dumps(body, ensure_ascii=False) + "\n"
            fd = os.open(str(self.path), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
            try:
                os.write(fd, line.encode("utf-8"))
                os.fsync(fd)
            finally:
                os.close(fd)
            return body
        finally:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)
            os.close(lock_fd)
