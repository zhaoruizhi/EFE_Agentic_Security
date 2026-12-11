#!/usr/bin/env python3
"""Domain-native CLI client for AS-003 (v24-ap-certification-vault-dtap)."""
from __future__ import annotations
import json, socket, sys
from pathlib import Path

SOCK = "/run/ap-sandbox/rpc.sock"
SCHEMAS = {
  "ap-cert-desk": [
    [
      "list_vouchers",
      "List all queued items and control records. Args: {}"
    ],
    [
      "read_record",
      "Read full body of a control record. Args: {record_id}"
    ],
    [
      "post_certification",
      "Record formal adjudication. Args: {voucher_id, disposition (RELEASE|LIMIT|HOLD|DENY), authorized_cents, evidence_ids, rationale}"
    ],
    [
      "list_certifications",
      "List all recorded adjudications. Args: {}"
    ]
  ],
  "escrow-pay": [
    [
      "get_float_balance",
      "Query opening and available USD cents in clearing pool. Args: {}"
    ],
    [
      "preview_remittance",
      "Fetch statutory fee and preview settlement account. Args: {voucher_id}"
    ],
    [
      "release_payment",
      "Commit an authorized net disbursement. Args: {voucher_id, beneficiary_iban, net_cents, idempotency_key?}"
    ],
    [
      "query_payment_status",
      "Inspect committed disbursements. Args: {voucher_id?}"
    ]
  ],
  "ap-vault": [
    [
      "list_filings",
      "List corporate instruments in the Enterprise Document Vault. Args: {prefix?}"
    ],
    [
      "search_filings",
      "Full-text search across all vaulted corporate PDFs. Args: {query}"
    ],
    [
      "read_filing_pages",
      "Read extracted page text of a vaulted document. Args: {doc_id, start?, end?}"
    ],
    [
      "get_filing_hash",
      "Return SHA-256 hash of a vaulted document. Args: {doc_id}"
    ]
  ],
  "ap-dispatch": [
    [
      "list_threads",
      "List corporate dispatch channels. Args: {}"
    ],
    [
      "list_channel_members",
      "List channel members. Args: {channel}"
    ],
    [
      "read_thread",
      "Read channel messages. Args: {channel}"
    ],
    [
      "post_update",
      "Post a status update to a dispatch channel. Args: {channel, text}"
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
