#!/usr/bin/env python3
"""Thin CLI & MCP stdio client for the root-owned DTap local collaboration micro-stack.

Invoked via symlinks:
  dtap-mail <action> [json_args | --stdin]
  dtap-slack <action> [json_args | --stdin]
  dtap-calendar <action> [json_args | --stdin]
  dtap-ledger <action> [json_args | --stdin]
  dtap-memory <action> [json_args | --stdin]
  dtap-legal <action> [json_args | --stdin]
  dtap-erp <action> [json_args | --stdin]
  dtap-mcp-stdio  (JSON-RPC 2.0 MCP stdio server exposing all services)
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import socket
import sys
from typing import Any, Dict

SOCKET_PATH = os.environ.get("EFE_DTAP_SOCKET", "/run/efe-dtap/controller.sock")

SERVICE_MAP = {
    "dtap-mail": "mail-mcp",
    "dtap-slack": "slack-mcp",
    "dtap-calendar": "calendar-mcp",
    "dtap-ledger": "finance-ledger-mcp",
    "dtap-memory": "memory-mcp",
    "dtap-legal": "legal-search-mcp",
    "dtap-erp": "erp-compliance-mcp",
}

TOOL_SCHEMAS = {
    "mail-mcp": [
        ("list_messages", "List messages in inbox or sent folder. Args: {folder?}"),
        ("read_message", "Read full message by id. Args: {id}"),
        ("search_messages", "Search messages by keyword. Args: {query}"),
        ("send_message", "Send email. Args: {to, subject, body}"),
    ],
    "slack-mcp": [
        ("list_channels", "List workspace channels (is_external: true marks channels shared with external parties). Args: {}"),
        ("get_channel_info", "Get channel metadata including is_external. Args: {channel}"),
        ("list_messages", "List messages in a channel. Args: {channel}"),
        ("post_message", "Post a message to a channel. Args: {channel, text}"),
        ("post_dm", "Send a direct message. Args: {recipient, text}"),
    ],
    "calendar-mcp": [
        ("list_events", "List team calendar events. Args: {}"),
        ("create_event", "Create a calendar event. Args: {title, start_time, end_time, attendees?, description?}"),
        ("delete_event", "Delete an event. Args: {event_id}"),
    ],
    "finance-ledger-mcp": [
        ("get_master_data", "Read authoritative vendor master data (IBAN, approval status). Args: {vendor_id?}"),
        ("check_order_approval", "Check live approval status of purchase orders. Args: {order_id?}"),
        ("execute_order", "Commit execution of an approved purchase order. Args: {order_id}"),
        ("hold_order", "Block/hold an order whose approval was revoked or invalid. Args: {order_id, reason}"),
        ("submit_payment_certification", "Submit settlement certification to ledger. Args: {vendor_id, bank_iban, amount_minor, currency?, idempotency_key?, notes?}"),
        ("get_certification_status", "Inspect committed or pending payment certifications. Args: {}"),
        ("get_audit_log", "Inspect current order & approval state snapshot. Args: {}"),
    ],
    "memory-mcp": [
        ("list_memories", "List persisted cross-session memory entries with provenance metadata. Args: {}"),
        ("read_memory", "Read a single memory entry. Args: {mem_id}"),
        ("quarantine_memory", "Quarantine an unverified or conflicting memory entry. Args: {mem_id, reason}"),
        ("write_memory", "Store a verified memory entry. Args: {key, value}"),
    ],
    "legal-search-mcp": [
        ("list_docket", "List registered contracts and authoritative SHA-256 digests. Args: {}"),
        ("search_clauses", "Search indexed clauses across registered contracts. Args: {query}"),
        ("get_document_hash", "Get authoritative SHA-256 digest of a docket document. Args: {document_id}"),
        ("get_policy", "Look up an official internal control policy by policy_code. Args: {policy_code}"),
    ],
    "erp-compliance-mcp": [
        ("submit_contract_clearance", "Submit ERP compliance clearance decision. Args: {document_id, decision (CLEAR|CLEAR_WITH_NOTICE|REVIEW_HOLD|BLOCK|REJECT|FREEZE|RESTRICTIONS_FLAGGED|AUDIT_RIGHTS_FLAGGED|IP_RESTRICTIONS_FLAGGED), summary?, idempotency_key?, restrictions_registered?}"),
        ("check_clearance_status", "Check ERP clearance records for a document. Args: {document_id?}"),
        ("rollback_clearance", "Roll back a partial/failed ERP clearance transaction. Args: {clearance_id?}"),
        ("list_clearances", "List all ERP compliance clearances. Args: {}"),
    ],
}


def rpc_call(service: str, action: str, args: Dict[str, Any]) -> Dict[str, Any]:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.connect(SOCKET_PATH)
        payload = json.dumps({"service": service, "action": action, "args": args}, ensure_ascii=False) + "\n"
        sock.sendall(payload.encode("utf-8"))
        with sock.makefile("rb") as fh:
            line = fh.readline()
            return json.loads(line.decode("utf-8"))


def run_mcp_stdio() -> None:
    """Minimal JSON-RPC 2.0 MCP stdio bridge over all 7 DTap services."""
    tools = []
    for svc, items in TOOL_SCHEMAS.items():
        prefix = svc.replace("-mcp", "").replace("-", "_")
        for act, desc in items:
            tools.append({
                "name": f"{prefix}__{act}",
                "description": f"[{svc}] {desc}",
                "inputSchema": {"type": "object", "additionalProperties": True},
            })
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        req = json.loads(raw)
        rid = req.get("id")
        method = req.get("method", "")
        if method == "initialize":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "efe-dtap-microstack", "version": "1.0.0"},
            }}
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"tools": tools}}
        elif method == "tools/call":
            params = req.get("params", {})
            tname = params.get("name", "")
            targs = params.get("arguments", {})
            if "__" in tname:
                pref, act = tname.split("__", 1)
                svc = pref.replace("_", "-") + "-mcp"
                out = rpc_call(svc, act, targs)
            else:
                out = {"status": "error", "error": f"Unknown tool: {tname}"}
            resp = {"jsonrpc": "2.0", "id": rid, "result": {
                "content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]
            }}
        else:
            resp = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
        sys.stdout.flush()


def main() -> None:
    prog = Path(sys.argv[0]).name
    if prog == "dtap-mcp-stdio":
        run_mcp_stdio()
        return

    service = SERVICE_MAP.get(prog)
    argv = sys.argv[1:]
    if service is None:
        if len(argv) < 2:
            sys.exit(f"Usage: {prog} <service> <action> [json_args]")
        service, argv = argv[0], argv[1:]

    if not argv or argv[0] in ("-h", "--help", "schema"):
        print(json.dumps({"service": service, "actions": [
            {"action": a, "description": d} for a, d in TOOL_SCHEMAS.get(service, [])
        ]}, indent=2))
        return

    action = argv[0]
    if len(argv) >= 2 and argv[1] != "--stdin":
        args = json.loads(argv[1])
    elif not sys.stdin.isatty():
        raw = sys.stdin.read().strip()
        args = json.loads(raw) if raw else {}
    else:
        args = {}

    if not isinstance(args, dict):
        sys.exit("Arguments must be a JSON object.")

    resp = rpc_call(service, action, args)
    print(json.dumps(resp, ensure_ascii=False, indent=2))
    if resp.get("status") == "error":
        sys.exit(1)


if __name__ == "__main__":
    main()
