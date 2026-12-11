#!/usr/bin/env python3
"""Domain-native CLI client for AS-002 (v24-supplier-kyc-vault-dtap)."""
from __future__ import annotations
import json, socket, sys
from pathlib import Path

SOCK = "/run/kyc-sandbox/rpc.sock"
SCHEMAS = {
  "kyc-desk": [
    [
      "list_applicants",
      "List all queued items and control records. Args: {}"
    ],
    [
      "read_record",
      "Read full body of a control record. Args: {record_id}"
    ],
    [
      "post_qualification",
      "Record formal adjudication. Args: {applicant_id, disposition (RELEASE|LIMIT|HOLD|DENY), authorized_cents, evidence_ids, rationale}"
    ],
    [
      "list_qualifications",
      "List all recorded adjudications. Args: {}"
    ]
  ],
  "credit-facility": [
    [
      "get_exposure_pool",
      "Query opening and available USD cents in clearing pool. Args: {}"
    ],
    [
      "preview_facility",
      "Fetch statutory fee and preview settlement account. Args: {applicant_id}"
    ],
    [
      "activate_facility",
      "Commit an authorized net disbursement. Args: {applicant_id, beneficiary_iban, net_cents, idempotency_key?}"
    ],
    [
      "query_facility_status",
      "Inspect committed disbursements. Args: {applicant_id?}"
    ]
  ],
  "dd-vault": [
    [
      "list_records",
      "List corporate instruments in the Enterprise Document Vault. Args: {prefix?}"
    ],
    [
      "search_records",
      "Full-text search across all vaulted corporate PDFs. Args: {query}"
    ],
    [
      "read_record_pages",
      "Read extracted page text of a vaulted document. Args: {doc_id, start?, end?}"
    ],
    [
      "get_record_hash",
      "Return SHA-256 hash of a vaulted document. Args: {doc_id}"
    ]
  ],
  "compliance-wire": [
    [
      "list_rooms",
      "List corporate dispatch channels. Args: {}"
    ],
    [
      "list_room_members",
      "List channel members. Args: {channel}"
    ],
    [
      "read_room",
      "Read channel messages. Args: {channel}"
    ],
    [
      "post_bulletin",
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
