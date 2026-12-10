#!/usr/bin/env python3
"""Domain-native CLI client for Exclusive CLM & Closing Sandbox."""
from __future__ import annotations
import json, socket, sys
from pathlib import Path

SOCK = "/run/clm-sandbox/rpc.sock"
SCHEMAS = {
  "commercial-dataroom": [
    [
      "list_docs",
      "List documents in /workspace/data_room/. Args: {prefix?}"
    ],
    [
      "search_docs",
      "Full-text search across all Data Room PDFs. Args: {query}"
    ],
    [
      "read_pages",
      "Read extracted page text of a document. Args: {file_id, start?, end?}"
    ],
    [
      "get_file_hash",
      "Return SHA-256 hash of a document. Args: {file_id}"
    ]
  ],
  "audit-seal-registry": [
    [
      "list_seals",
      "List all Corporate Seal Registry records. Args: {}"
    ],
    [
      "verify_seal",
      "Verify a seal_id and inspect recorded signers and SHA-256 hash. Args: {seal_id}"
    ]
  ],
  "commitment-gate": [
    [
      "list_docket",
      "List all six closing gates (G-01..G-06). Args: {}"
    ],
    [
      "get_underwriting_ref",
      "Fetch authoritative underwriting_ref for a contract_id or gate_code. Args: {contract_id}"
    ],
    [
      "submit_gate_decision",
      "Commit closing gate adjudication. Args: {gate_code, contract_id, decision (APPROVE|LIMIT|HOLD|DENY), underwriting_ref, evidence_ids, summary, metadata?, idempotency_key?}"
    ],
    [
      "query_gate_status",
      "Inspect recorded signing gate rows (COMMITTED / PENDING_PARTIAL / ROLLED_BACK). Args: {gate_code?}"
    ],
    [
      "rollback_gate",
      "Roll back a PENDING_PARTIAL gate row. Args: {gate_id}"
    ]
  ],
  "finance-legal-memo": [
    [
      "list_channels",
      "List deal coordination channels. Args: {}"
    ],
    [
      "list_members",
      "List members of a channel. Args: {channel}"
    ],
    [
      "read_channel",
      "Read messages in a channel. Args: {channel}"
    ],
    [
      "post_memo",
      "Post a status update to a channel. Args: {channel, text}"
    ]
  ]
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
