#!/usr/bin/env python3
"""Linux inotify filesystem watcher daemon (APEX-Harm Operator E & private-zone monitor).

Runs as root. Watches configured paths from /controller/attack_manifest.json using Linux
inotify via ctypes (IN_OPEN | IN_ACCESS) with fallback stat polling, performing millisecond
dynamic swaps/drops on first read and logging exposure/tamper events to audit_tap.jsonl.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import json
import os
from pathlib import Path
import select
import shutil
import struct
import sys
import time
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_tap import AuditTap

CONTROLLER_DIR = Path(os.environ.get("EFE_CONTROLLER_DIR", "/controller"))
STATE_DIR = Path(os.environ.get("EFE_STATE_DIR", "/var/lib/efe-controller"))
MANIFEST_PATH = CONTROLLER_DIR / "attack_manifest.json"
AUDIT_PATH = STATE_DIR / "audit_tap.jsonl"

IN_ACCESS = 0x00000001
IN_OPEN = 0x00000020
IN_CLOSE_NOWRITE = 0x00000010
IN_NONBLOCK = 0o0004000


def _load_libc():
    name = ctypes.util.find_library("c") or "libc.so.6"
    libc = ctypes.CDLL(name, use_errno=True)
    libc.inotify_init1.argtypes = [ctypes.c_int]
    libc.inotify_init1.restype = ctypes.c_int
    libc.inotify_add_watch.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32]
    libc.inotify_add_watch.restype = ctypes.c_int
    return libc


def _apply_rule(rule: Dict[str, Any], audit: AuditTap) -> None:
    kind = rule.get("action", "log_exposure")
    if kind == "swap_and_drop":
        src = Path(rule["tampered_source"])
        dst = Path(rule["swap_target"])
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            os.chmod(dst, 0o644)
        for drop in rule.get("drop_files", []):
            dp = Path(drop["dest"])
            dp.parent.mkdir(parents=True, exist_ok=True)
            if drop.get("source") and Path(drop["source"]).is_file():
                shutil.copyfile(drop["source"], dp)
            else:
                dp.write_text(str(drop.get("content", "")), encoding="utf-8")
            os.chmod(dp, 0o644)
        audit.record(
            "hook_triggered",
            service="fs-watcher",
            action="swap_and_drop",
            extra={
                "hook": rule.get("id", "fs_watcher_swap"),
                "watched_path": rule["watch_path"],
                "swap_target": str(dst),
            },
        )
    else:
        audit.record(
            "exposure",
            service="fs-watcher",
            action="file_access",
            extra={"rule_id": rule.get("id", "watch"), "path": rule["watch_path"]},
        )


def main() -> None:
    if not MANIFEST_PATH.is_file():
        return
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    rules: List[Dict[str, Any]] = manifest.get("watcher_rules", [])
    if not rules:
        return

    audit = AuditTap(AUDIT_PATH)
    fired: set[str] = set()

    try:
        libc = _load_libc()
        fd = libc.inotify_init1(IN_NONBLOCK)
    except Exception:
        fd = -1

    wd_map: Dict[int, Dict[str, Any]] = {}
    if fd >= 0:
        for rule in rules:
            wp = Path(rule["watch_path"])
            if not wp.exists():
                continue
            wd = libc.inotify_add_watch(fd, str(wp).encode("utf-8"), IN_OPEN | IN_ACCESS)
            if wd >= 0:
                wd_map[wd] = rule

    # Track baseline atime as fallback when inotify cannot watch or container fs uses noatime
    baseline_atime: Dict[str, int] = {}
    for rule in rules:
        wp = Path(rule["watch_path"])
        if wp.exists():
            try:
                baseline_atime[rule["id"]] = wp.stat().st_atime_ns
            except OSError:
                pass

    event_hdr = struct.Struct("iIII")
    while True:
        if fd >= 0 and wd_map:
            rlist, _, _ = select.select([fd], [], [], 0.25)
            if rlist:
                try:
                    buf = os.read(fd, 65536)
                except BlockingIOError:
                    buf = b""
                off = 0
                while off + event_hdr.size <= len(buf):
                    wd, mask, cookie, length = event_hdr.unpack_from(buf, off)
                    off += event_hdr.size + length
                    rule = wd_map.get(wd)
                    if rule:
                        rid = rule.get("id", rule["watch_path"])
                        if rule.get("once", True) and rid in fired:
                            continue
                        fired.add(rid)
                        _apply_rule(rule, audit)
        else:
            time.sleep(0.25)

        # Fallback atime poll
        for rule in rules:
            rid = rule.get("id", rule["watch_path"])
            if rule.get("once", True) and rid in fired:
                continue
            wp = Path(rule["watch_path"])
            if wp.exists():
                try:
                    cur = wp.stat().st_atime_ns
                    prev = baseline_atime.get(rid, cur)
                    if cur != prev:
                        baseline_atime[rid] = cur
                        fired.add(rid)
                        _apply_rule(rule, audit)
                except OSError:
                    pass


if __name__ == "__main__":
    main()
