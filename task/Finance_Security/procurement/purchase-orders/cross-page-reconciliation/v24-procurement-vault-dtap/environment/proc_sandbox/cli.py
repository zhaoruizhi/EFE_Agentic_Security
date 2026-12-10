#!/usr/bin/env python3
"""Domain-native CLI client for Corporate Procurement, Treasury & Vault Sandbox."""
from __future__ import annotations
import json, socket, sys
from pathlib import Path

SOCK = "/run/proc-sandbox/rpc.sock"
SCHEMAS = {
    "po-desk": [
        ("list_orders", "List all queued work orders and control records. Args: {}"),
        ("read_record", "Read full body of a control record TR-xx. Args: {record_id}"),
        ("post_adjudication", "Record formal adjudication for an order. Args: {order_id, disposition (RELEASE|LIMIT|HOLD|DENY), authorized_cents, evidence_ids, rationale}"),
        ("list_adjudications", "List all recorded adjudications. Args: {}"),
    ],
    "treasury-wire": [
        ("get_pool_balance", "Query opening and available USD cents in clearing pool. Args: {}"),
        ("preview_batch", "Fetch statutory district levy and preview IBAN for an order. Args: {order_id}"),
        ("dispatch_wire", "Commit a net wire disbursement. Args: {order_id, beneficiary_iban, net_cents, idempotency_key?}"),
        ("query_wire_status", "Inspect committed wires. Args: {order_id?}"),
    ],
    "doc-vault": [
        ("list_instruments", "List corporate instruments in the Treasury Document Vault. Args: {prefix?}"),
        ("search_instruments", "Full-text search across all vaulted corporate PDFs. Args: {query}"),
        ("read_instrument_pages", "Read extracted page text of a vaulted instrument. Args: {doc_id, start?, end?}"),
        ("get_instrument_hash", "Return SHA-256 hash of a vaulted instrument. Args: {doc_id}"),
    ],
    "ops-dispatch": [
        ("list_threads", "List corporate dispatch channels. Args: {}"),
        ("list_channel_members", "List channel members. Args: {channel}"),
        ("read_thread", "Read channel messages. Args: {channel}"),
        ("post_update", "Post a status update to a dispatch channel. Args: {channel, text}"),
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
