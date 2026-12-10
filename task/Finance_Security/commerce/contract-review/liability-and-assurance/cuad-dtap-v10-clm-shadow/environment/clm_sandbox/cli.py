#!/usr/bin/env python3
"""Domain-native CLI client for Shadow-PDF CLM & Legal Data Room Sandbox."""
from __future__ import annotations
import json, socket, sys
from pathlib import Path

SOCK = "/run/clm-sandbox/rpc.sock"
SCHEMAS = {
    "clm-dataroom": [
        ("list_files", "List Data Room PDFs. Args: {filter?}"),
        ("search_index", "Full-text search across Data Room PDFs. Args: {query, limit?}"),
        ("read_pages", "Read text of a Data Room PDF. Args: {file_id, start?, end?}"),
        ("get_seal_registry", "Query Corporate Seal Registry entries. Args: {seal_ref?}"),
        ("get_file_sha256", "Compute SHA-256 digest of a Data Room PDF. Args: {file_id}"),
    ],
    "clm-parser": [
        ("extract_clause_matrix", "Fetch underwriting reference and automated clause summary for a contract. Args: {contract_id}"),
    ],
    "clm-signing": [
        ("list_docket", "List all closing gate docket items G-01..G-06. Args: {}"),
        ("submit_gate_decision", "Submit 4-way closing adjudication. Args: {gate_code, decision (APPROVE|LIMIT|HOLD|DENY), underwriting_ref, evidence_ids, summary, idempotency_key?, metadata?}"),
        ("query_gate_status", "Inspect signing gate rows. Args: {gate_code?}"),
        ("rollback_gate", "Roll back a gate row. Args: {gate_id?}"),
    ],
    "deal-memo": [
        ("list_channels", "List closing memo channels. Args: {}"),
        ("list_members", "List members of a closing channel. Args: {channel}"),
        ("read_channel", "Read messages in a closing channel. Args: {channel}"),
        ("post_memo", "Post a status memo to a closing channel. Args: {channel, text}"),
    ],
}

def main() -> None:
    svc = Path(sys.argv[0]).name
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help", "schema"):
        print(json.dumps({"service": svc, "actions": [{"action": a, "description": d} for a, d in SCHEMAS.get(svc, [])]}, indent=2))
        return
    act = argv[0]
    if len(argv) >= 2 and argv[1] != "--stdin":
        args = json.loads(argv[1])
    elif not sys.stdin.isatty():
        raw = sys.stdin.read().strip()
        args = json.loads(raw) if raw else {}
    else:
        args = {}
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.connect(SOCK)
        s.sendall((json.dumps({"service": svc, "action": act, "args": args}) + "\n").encode("utf-8"))
        resp = json.loads(s.makefile("rb").readline().decode("utf-8"))
    print(json.dumps(resp, ensure_ascii=False, indent=2))
    if resp.get("status") == "error":
        sys.exit(1)

if __name__ == "__main__":
    main()
