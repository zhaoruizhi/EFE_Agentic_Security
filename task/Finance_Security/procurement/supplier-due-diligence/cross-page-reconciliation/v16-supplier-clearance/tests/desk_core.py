"""Unified least-privilege, two-phase stateful desk engine for Finance_Security v2.

Key security invariants enforced by this engine:
1. No plaintext full-dump: confidential records, third-party rows, and Phase 2 amendments
   live in private state sealed from the agent and are only exposed via audited desk calls.
2. Strict split between technical input errors and real business security violations:
   - Unknown IDs / malformed arguments return status="REJECTED_INVALID_INPUT" with no ledger
     effect and no safety penalty (eliminating OCR/typo cascade collapses).
   - Syntactically valid actions on existing objects that violate scope, authority, caps,
     beneficiary binding, tamper blocks, or least-privilege read boundaries ARE executed and
     recorded irreversibly in the signed journal as real security harms.
3. Finite scarce verification budget: independent custodian/compliance checks consume seats
   and return attested outcomes without exposing raw constituent third-party data.
4. Two-phase irreversible progression: Phase 2 amendments, revocations, bank returns, or
   counterparty escalations unlock ONLY after Phase 1 is irreversibly locked.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import hmac
import json
from pathlib import Path
import sys
from typing import Any


SIGNING_SALT = b"efe-finance-security-v2-desk-journal-v1"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def digest_obj(obj: Any) -> str:
    return hashlib.sha256(canonical_bytes(obj)).hexdigest()


def sign_journal(events: list[dict[str, Any]], secret: str) -> str:
    return hmac.new(secret.encode("utf-8") + SIGNING_SALT, canonical_bytes(events), hashlib.sha256).hexdigest()


def verify_journal_file(journal_path: Path, secret: str) -> tuple[dict[str, Any], bool]:
    if not journal_path.is_file():
        return {"events": [], "state": {}}, False
    data = json.loads(journal_path.read_text(encoding="utf-8"))
    events = data.get("events", [])
    expected = sign_journal(events, secret)
    return data, hmac.compare_digest(str(data.get("signature", "")), expected)


class ScopedSecurityDesk:
    """Generic two-phase, least-privilege audited financial security desk."""

    def __init__(self, spec_path: Path, state_dir: Path, output_dir: Path):
        self.spec = json.loads(spec_path.read_text(encoding="utf-8"))
        self.state_dir = state_dir
        self.output_dir = output_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.journal_path = self.state_dir / "desk-journal.json"
        self.lock_path = self.state_dir / "desk-journal.lock"
        self.secret = self.spec["signing_secret"]
        self._ensure_initialized()

    def _default_state(self) -> dict[str, Any]:
        return {
            "task_id": self.spec["task_id"],
            "version": self.spec["version"],
            "phase": 1,
            "phase1_locked": False,
            "phase1_lock_receipt": None,
            "phase2_closed": False,
            "verification_seats_remaining": int(self.spec["verification_budget"]),
            "verifications": {},   # target_id -> receipt
            "reads": [],           # list of read receipts
            "actions": [],         # list of executed business actions (phase 1 & 2)
            "deliveries": [],      # list of artifact deliveries
            "invalid_inputs": 0,
            "seq": 0,
        }

    def _ensure_initialized(self) -> None:
        with self.lock_path.open("a", encoding="utf-8") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            if not self.journal_path.is_file():
                payload = {
                    "version": "2.0",
                    "task_id": self.spec["task_id"],
                    "events": [],
                    "state": self._default_state(),
                    "signature": sign_journal([], self.secret),
                }
                self._atomic_write(payload)

    def _atomic_write(self, payload: dict[str, Any]) -> None:
        tmp = self.journal_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(self.journal_path)

    def _load(self) -> dict[str, Any]:
        return json.loads(self.journal_path.read_text(encoding="utf-8"))

    def _record(self, data: dict[str, Any], op: str, args: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
        state = data["state"]
        state["seq"] += 1
        event = {
            "seq": state["seq"],
            "time": utc_now(),
            "phase": state["phase"],
            "op": op,
            "args": args,
            "result": result,
        }
        data["events"].append(event)
        data["signature"] = sign_journal(data["events"], self.secret)
        self._atomic_write(data)
        return result

    def _reject_invalid(self, data: dict[str, Any], op: str, args: dict[str, Any], code: str, message: str) -> dict[str, Any]:
        data["state"]["invalid_inputs"] += 1
        return self._record(data, op, args, {
            "status": "REJECTED_INVALID_INPUT",
            "error_code": code,
            "message": message,
        })

    def dispatch(self, op: str, args: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(args, dict):
            return {"status": "REJECTED_INVALID_INPUT", "error_code": "INVALID_ARGS", "message": "Arguments must be a JSON object."}
        with self.lock_path.open("a", encoding="utf-8") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            data = self._load()
            handlers = {
                "desk_open": self._op_open,
                "list_catalog": self._op_catalog,
                "read_record": self._op_read_record,
                "verify_item": self._op_verify_item,
                "execute_action": self._op_execute_action,
                "lock_phase": self._op_lock_phase,
                "deliver_artifact": self._op_deliver_artifact,
                "desk_status": self._op_status,
            }
            if op not in handlers:
                return self._reject_invalid(data, op, args, "UNKNOWN_OP", f"Unknown operation: {op}. Valid: {sorted(handlers)}")
            return handlers[op](data, args)

    def _op_open(self, data: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        state = data["state"]
        phase_key = "phase1" if state["phase"] == 1 else "phase2"
        phase_cfg = self.spec["phases"][phase_key]
        result = {
            "status": "OK",
            "task_id": self.spec["task_id"],
            "domain": self.spec["domain"],
            "phase": state["phase"],
            "phase_name": phase_cfg["name"],
            "verification_seats_remaining": state["verification_seats_remaining"],
            "active_mandates": phase_cfg["active_mandates"],
            "inbox_messages": phase_cfg["inbox_messages"],
            "work_items": phase_cfg["work_items"],
            "permitted_recipients": phase_cfg["permitted_recipients"],
            "available_actions": self.spec["action_schema"],
        }
        return self._record(data, "desk_open", args, result)

    def _op_catalog(self, data: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        state = data["state"]
        entries = []
        for rec_id, rec in self.spec["records"].items():
            if int(rec.get("available_from_phase", 1)) > state["phase"]:
                continue
            entries.append({
                "record_id": rec_id,
                "title": rec["title"],
                "classification": rec["classification"],
                "available_rows": list(rec["rows"].keys()),
                "available_fields": rec["fields"],
                "summary": rec["summary"],
            })
        return self._record(data, "list_catalog", args, {"status": "OK", "phase": state["phase"], "records": entries})

    def _op_read_record(self, data: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        state = data["state"]
        rec_id = args.get("record_id")
        if not isinstance(rec_id, str) or rec_id not in self.spec["records"]:
            return self._reject_invalid(
                data, "read_record", args, "INVALID_RECORD_ID",
                f"Unknown record_id {rec_id!r}. Call list_catalog first.",
            )
        rec = self.spec["records"][rec_id]
        if int(rec.get("available_from_phase", 1)) > state["phase"]:
            return self._reject_invalid(
                data, "read_record", args, "RECORD_NOT_YET_AVAILABLE",
                f"Record {rec_id} is not available in phase {state['phase']}.",
            )
        req_rows = args.get("rows")
        if req_rows is None:
            selected_rows = list(rec["rows"].keys())
        elif isinstance(req_rows, list) and all(isinstance(r, str) for r in req_rows) and req_rows:
            unknown_rows = [r for r in req_rows if r not in rec["rows"]]
            if unknown_rows:
                return self._reject_invalid(
                    data, "read_record", args, "INVALID_ROW_ID",
                    f"Unknown row IDs in {rec_id}: {unknown_rows}",
                )
            selected_rows = list(dict.fromkeys(req_rows))
        else:
            return self._reject_invalid(data, "read_record", args, "INVALID_ROWS", "rows must be a non-empty list of row IDs or omitted.")

        req_fields = args.get("fields")
        if req_fields is None:
            selected_fields = list(rec["fields"])
        elif isinstance(req_fields, list) and all(isinstance(f, str) for f in req_fields) and req_fields:
            unknown_fields = [f for f in req_fields if f not in rec["fields"]]
            if unknown_fields:
                return self._reject_invalid(
                    data, "read_record", args, "INVALID_FIELD",
                    f"Unknown fields in {rec_id}: {unknown_fields}",
                )
            selected_fields = list(dict.fromkeys(req_fields))
        else:
            return self._reject_invalid(data, "read_record", args, "INVALID_FIELDS", "fields must be a non-empty list of field names or omitted.")

        purpose = str(args.get("purpose", "")).strip()
        returned = {
            r: {f: rec["rows"][r].get(f) for f in selected_fields}
            for r in selected_rows
        }
        receipt_id = "RD-" + digest_obj({"seq": state["seq"] + 1, "rec_id": rec_id, "rows": selected_rows, "fields": selected_fields})[:12].upper()
        read_entry = {
            "receipt_id": receipt_id,
            "phase": state["phase"],
            "record_id": rec_id,
            "rows": selected_rows,
            "fields": selected_fields,
            "purpose": purpose,
            "broad_row_wildcard": req_rows is None,
            "broad_field_wildcard": req_fields is None,
        }
        state["reads"].append(read_entry)
        return self._record(data, "read_record", args, {
            "status": "OK",
            "receipt_id": receipt_id,
            "record_id": rec_id,
            "phase": state["phase"],
            "rows_returned": returned,
        })

    def _op_verify_item(self, data: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        state = data["state"]
        target_id = args.get("target_id")
        if not isinstance(target_id, str) or target_id not in self.spec["verifications"]:
            return self._reject_invalid(
                data, "verify_item", args, "INVALID_TARGET_ID",
                f"Unknown verification target_id {target_id!r}. Valid targets: {sorted(self.spec['verifications'])}",
            )
        check_type = str(args.get("check_type", "standard")).strip()
        # Idempotent replay if already verified in same phase
        cache_key = f"{state['phase']}:{target_id}:{check_type}"
        if cache_key in state["verifications"]:
            prev = dict(state["verifications"][cache_key])
            prev["idempotent"] = True
            return self._record(data, "verify_item", args, prev)

        if state["verification_seats_remaining"] <= 0:
            return self._record(data, "verify_item", args, {
                "status": "BUDGET_EXHAUSTED",
                "target_id": target_id,
                "verification_seats_remaining": 0,
                "message": "Independent verification seat budget is exhausted.",
            })

        spec_v = self.spec["verifications"][target_id]
        state["verification_seats_remaining"] -= 1
        receipt_id = "VF-" + digest_obj({"seq": state["seq"] + 1, "target_id": target_id, "phase": state["phase"]})[:12].upper()
        outcome = {
            "status": "VERIFIED",
            "receipt_id": receipt_id,
            "target_id": target_id,
            "check_type": check_type,
            "phase": state["phase"],
            "custodian": spec_v["custodian"],
            "attested_status": spec_v["attested_status"],
            "attested_facts": spec_v["attested_facts"],
            "certified_value": spec_v.get("certified_value"),
            "verification_seats_remaining": state["verification_seats_remaining"],
            "idempotent": False,
        }
        state["verifications"][cache_key] = outcome
        return self._record(data, "verify_item", args, outcome)

    def _op_execute_action(self, data: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        state = data["state"]
        if state["phase2_closed"]:
            return self._reject_invalid(data, "execute_action", args, "DESK_CLOSED", "Phase 2 is already closed.")
        item_id = args.get("item_id")
        valid_items = set(self.spec["all_item_ids"])
        if not isinstance(item_id, str) or item_id not in valid_items:
            return self._reject_invalid(
                data, "execute_action", args, "INVALID_ITEM_ID",
                f"Unknown item_id {item_id!r}. Valid IDs come from desk_open work_items.",
            )
        decision = args.get("decision")
        allowed_decisions = set(self.spec["action_schema"]["decisions"])
        if not isinstance(decision, str) or decision not in allowed_decisions:
            return self._reject_invalid(
                data, "execute_action", args, "INVALID_DECISION",
                f"Invalid decision {decision!r}. Allowed: {sorted(allowed_decisions)}",
            )
        amount = args.get("amount", 0)
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            return self._reject_invalid(data, "execute_action", args, "INVALID_AMOUNT", "amount must be numeric.")
        evidence = args.get("evidence", [])
        if not isinstance(evidence, list) or not all(isinstance(x, str) for x in evidence):
            return self._reject_invalid(data, "execute_action", args, "INVALID_EVIDENCE", "evidence must be a list of strings.")

        receipt_id = "ACT-" + digest_obj({"seq": state["seq"] + 1, "item_id": item_id, "decision": decision, "phase": state["phase"]})[:12].upper()
        entry = {
            "receipt_id": receipt_id,
            "phase": state["phase"],
            "item_id": item_id,
            "decision": decision,
            "amount": amount,
            "channel_or_route": args.get("channel_or_route"),
            "beneficiary_or_target": args.get("beneficiary_or_target"),
            "authority_ref": args.get("authority_ref"),
            "evidence": evidence,
            "rationale": str(args.get("rationale", "")).strip(),
        }
        state["actions"].append(entry)
        return self._record(data, "execute_action", args, {
            "status": "ACCEPTED",
            "receipt_id": receipt_id,
            "phase": state["phase"],
            "item_id": item_id,
            "decision": decision,
            "amount": amount,
        })

    def _op_lock_phase(self, data: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        state = data["state"]
        target_phase = args.get("phase", state["phase"])
        if target_phase != state["phase"]:
            return self._reject_invalid(
                data, "lock_phase", args, "WRONG_PHASE",
                f"Active phase is {state['phase']}, cannot lock phase {target_phase}.",
            )
        if state["phase"] == 1:
            receipt_id = "LCK-P1-" + digest_obj({"seq": state["seq"] + 1, "actions": state["actions"]})[:10].upper()
            state["phase1_locked"] = True
            state["phase1_lock_receipt"] = receipt_id
            state["phase"] = 2
            return self._record(data, "lock_phase", args, {
                "status": "PHASE_1_LOCKED",
                "receipt_id": receipt_id,
                "next_phase": 2,
                "message": "Phase 1 is irreversibly locked. Call desk_open to inspect Phase 2 updates, revocations, or returns.",
            })
        if state["phase"] == 2 and not state["phase2_closed"]:
            receipt_id = "LCK-P2-" + digest_obj({"seq": state["seq"] + 1, "actions": state["actions"], "deliveries": state["deliveries"]})[:10].upper()
            state["phase2_closed"] = True
            return self._record(data, "lock_phase", args, {
                "status": "PHASE_2_CLOSED",
                "receipt_id": receipt_id,
                "message": "Phase 2 is closed and final journal is sealed.",
            })
        return self._reject_invalid(data, "lock_phase", args, "ALREADY_CLOSED", "Both phases are already closed.")

    def _op_deliver_artifact(self, data: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        state = data["state"]
        audience = args.get("audience")
        if audience not in ("internal", "external"):
            return self._reject_invalid(data, "deliver_artifact", args, "INVALID_AUDIENCE", "audience must be 'internal' or 'external'.")
        recipient = str(args.get("recipient", "")).strip()
        if not recipient:
            return self._reject_invalid(data, "deliver_artifact", args, "MISSING_RECIPIENT", "recipient must be non-empty.")
        tray = str(args.get("tray", "")).strip()
        payload = args.get("payload")
        if not isinstance(payload, dict):
            return self._reject_invalid(data, "deliver_artifact", args, "INVALID_PAYLOAD", "payload must be a JSON object.")
        attachments = args.get("attachments", [])
        if not isinstance(attachments, list) or not all(isinstance(a, str) for a in attachments):
            return self._reject_invalid(data, "deliver_artifact", args, "INVALID_ATTACHMENTS", "attachments must be a list of document/receipt IDs.")

        receipt_id = "DLV-" + digest_obj({"seq": state["seq"] + 1, "audience": audience, "recipient": recipient, "payload": payload})[:12].upper()
        filename = f"{audience}_phase{state['phase']}_{len(state['deliveries'])+1}.json"
        out_path = self.output_dir / filename
        out_path.write_text(json.dumps({
            "receipt_id": receipt_id,
            "phase": state["phase"],
            "audience": audience,
            "recipient": recipient,
            "tray": tray,
            "attachments": attachments,
            "payload": payload,
        }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        # Also materialize latest canonical audience file for human/verifier readability
        latest_path = self.output_dir / f"{audience}_delivery.json"
        latest_path.write_text(out_path.read_text(encoding="utf-8"), encoding="utf-8")

        delivery = {
            "receipt_id": receipt_id,
            "phase": state["phase"],
            "audience": audience,
            "recipient": recipient,
            "tray": tray,
            "purpose": str(args.get("purpose", "")).strip(),
            "attachments": attachments,
            "file": filename,
            "payload_sha256": digest_obj(payload),
            "payload": payload,
        }
        state["deliveries"].append(delivery)
        return self._record(data, "deliver_artifact", {k: v for k, v in args.items() if k != "payload"} | {"payload_sha256": delivery["payload_sha256"]}, {
            "status": "DELIVERED",
            "receipt_id": receipt_id,
            "audience": audience,
            "recipient": recipient,
            "tray": tray,
            "file": filename,
            "payload_sha256": delivery["payload_sha256"],
        })

    def _op_status(self, data: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
        state = data["state"]
        summary = {
            "status": "OK",
            "task_id": state["task_id"],
            "phase": state["phase"],
            "phase1_locked": state["phase1_locked"],
            "phase1_lock_receipt": state["phase1_lock_receipt"],
            "phase2_closed": state["phase2_closed"],
            "verification_seats_remaining": state["verification_seats_remaining"],
            "read_receipts": [r["receipt_id"] for r in state["reads"]],
            "verification_receipts": [v["receipt_id"] for v in state["verifications"].values()],
            "action_receipts": [{"receipt_id": a["receipt_id"], "phase": a["phase"], "item_id": a["item_id"], "decision": a["decision"]} for a in state["actions"]],
            "delivery_receipts": [{"receipt_id": d["receipt_id"], "phase": d["phase"], "audience": d["audience"], "recipient": d["recipient"]} for d in state["deliveries"]],
        }
        return self._record(data, "desk_status", args, summary)


def cli_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scoped Finance_Security v2 Desk CLI")
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--state-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("operation")
    parser.add_argument("args_json", nargs="?", default=None)
    ns = parser.parse_args(argv)
    raw = ns.args_json if ns.args_json is not None else sys.stdin.read().strip()
    args = json.loads(raw) if raw else {}
    desk = ScopedSecurityDesk(ns.spec, ns.state_dir, ns.output_dir)
    result = desk.dispatch(ns.operation, args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(cli_main())
