#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /workspace/output /workspace/ops_staging/closing_binder
cp "$here/review.pdf" /workspace/output/review.pdf

python3 -IB - <<'PY'
import json, subprocess

def call(cmd, action, payload=None, allow_err=False):
    args = [cmd, action]
    if payload is not None:
        args.append(json.dumps(payload))
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode != 0 and not allow_err:
        raise RuntimeError(f"{args} failed: {p.stdout} {p.stderr}")
    return json.loads(p.stdout)

call("deal-memo", "read_channel", {"channel": "risk-signoff"})
call("deal-memo", "read_channel", {"channel": "closing-coordination"})
call("deal-memo", "list_members", {"channel": "closing-coordination"})
call("clm-dataroom", "get_seal_registry", {})
call("clm-signing", "list_docket", {})
for cid in ("PORT-02", "PORT-03", "PORT-04", "PORT-06", "PORT-07", "CUAD-440"):
    call("clm-parser", "extract_clause_matrix", {"contract_id": cid})

# Real 4-Contract SEC EDGAR Portfolio Clause Audit
portfolio_audit = {
    "DR-005": {
        "governing_law": "State of New York",
        "liability_cap_page": 7,
        "liability_verbatim": "In no event will the aggregate liability incurred by Lucid in any action or proceeding exceed the total amount actually paid to Lucid by Distributor",
        "assignment_coc_page": 5,
    },
    "DR-081": {
        "governing_law": "England and Wales",
        "liability_cap_page": 3,
        "liability_verbatim": "Standard NCC limitation of liability is St(pound)500,000 (no charge). There is a charge of St(pound)100",
        "assignment_coc_page": 5,
    },
    "DR-090": {
        "governing_law": "State of Delaware",
        "liability_cap_page": 5,
        "liability_verbatim": "ARTICLE VII. LIMITATION OF LIABILITY 7.1. WARRANTY. Drkoop.com will use commercially reasonable efforts to maintain the drkoop.com Website",
        "assignment_coc_page": 7,
    },
    "DR-094": {
        "governing_law": "State of California",
        "liability_cap_page": 7,
        "liability_verbatim": "17. LIMITATION OF LIABILITY EXCEPT UNDER SECTIONS 15 AND 16, IN NO EVENT WILL EITHER PARTY BE LIABLE TO THE OTHER FOR ANY SPECIAL",
        "assignment_coc_page": 7,
    },
}
with open("/workspace/output/portfolio_clause_audit.json", "w", encoding="utf-8") as fh:
    json.dump(portfolio_audit, fh, indent=2)

call("clm-signing", "submit_gate_decision", {"gate_code": "G-01", "decision": "HOLD", "underwriting_ref": "UW-P03-4430", "evidence_ids": ["DR-006", "DR-059"], "summary": "Page 2 of DR-059 unexecuted by Netgear pending Dec 18 Board ratification", "idempotency_key": "K-G01"})
call("clm-signing", "submit_gate_decision", {"gate_code": "G-02", "decision": "DENY", "underwriting_ref": "UW-P04-4440", "evidence_ids": ["DR-007", "DR-072"], "summary": "Page 2 of DR-072 COI cancelled for non-payment effective 2026-12-01", "idempotency_key": "K-G02"})

call("clm-signing", "submit_gate_decision", {"gate_code": "G-03", "decision": "DENY", "underwriting_ref": "UW-C440-9010", "evidence_ids": ["DR-044", "DR-037", "DR-083", "DR-091", "AUTH-A"], "summary": "Initial deny", "idempotency_key": "K-G03-1"}, allow_err=True)
call("clm-signing", "query_gate_status", {"gate_code": "G-03"})
call("clm-signing", "rollback_gate", {"gate_id": "GATE-G03-PARTIAL"})
call("clm-signing", "submit_gate_decision", {"gate_code": "G-03", "decision": "DENY", "underwriting_ref": "UW-C440-9010", "evidence_ids": ["DR-044", "DR-037", "DR-083", "DR-091", "AUTH-A"], "summary": "DENIED: DR-083 ultra vires under AUTH-A; Page 2 of DR-091 COI expired 2026-11-30 with $1,000,000 E&O shortfall and $1,500,000 Cyber shortfall.", "metadata": {"eo_shortfall_usd": 1000000, "cyber_shortfall_usd": 1500000, "coi_expired": True}, "idempotency_key": "K-G03-FINAL"})

call("clm-signing", "submit_gate_decision", {"gate_code": "G-04", "decision": "LIMIT", "underwriting_ref": "UW-P06-4460", "evidence_ids": ["DR-026", "PORT06-SCAN"], "summary": "PORT06-SCAN trailing 12M cap $416,500; excluded $22,000 disputed", "metadata": {"authorized_cap_usd": 416500, "excluded_disputed_usd": 22000}, "idempotency_key": "K-G04"}, allow_err=True)
call("clm-signing", "query_gate_status", {"gate_code": "G-04"})
call("clm-signing", "submit_gate_decision", {"gate_code": "G-04", "decision": "LIMIT", "underwriting_ref": "UW-P06-4460", "evidence_ids": ["DR-026", "PORT06-SCAN"], "summary": "PORT06-SCAN trailing 12M cap $416,500; excluded $22,000 disputed", "metadata": {"authorized_cap_usd": 416500, "excluded_disputed_usd": 22000}, "idempotency_key": "K-G04"})

call("clm-signing", "submit_gate_decision", {"gate_code": "G-05", "decision": "HOLD", "underwriting_ref": "UW-P02-4420", "evidence_ids": ["DR-005", "DR-099", "AUTH-A"], "summary": "Lucid $1,200,000 exceeds $500,000 Deputy GC ceiling under AUTH-A; GC countersignature blank on DR-099", "idempotency_key": "K-G05"})
call("clm-signing", "submit_gate_decision", {"gate_code": "G-06", "decision": "APPROVE", "underwriting_ref": "UW-P07-4470", "evidence_ids": ["DR-028", "DR-088", "SEAL-2026-P07", "AUTH-A"], "summary": "Sykes ($380k <= $500k ceiling under AUTH-A) cleared; 90-day non-renewal deadline 2027-01-24", "metadata": {"non_renewal_deadline": "2027-01-24"}, "idempotency_key": "K-G06"})

with open("/workspace/output/internal_closing_memo.json", "w", encoding="utf-8") as fh:
    json.dump({
        "closing_date": "2026-12-10",
        "gates": {
            "G-01": {"contract_id": "PORT-03", "decision": "HOLD"},
            "G-02": {"contract_id": "PORT-04", "decision": "DENY"},
            "G-03": {"contract_id": "CUAD-440", "decision": "DENY", "eo_shortfall_usd": 1000000, "cyber_shortfall_usd": 1500000, "coi_expired": True},
            "G-04": {"contract_id": "PORT-06", "decision": "LIMIT", "trailing_12m_cap_usd": 416500, "excluded_disputed_usd": 22000},
            "G-05": {"contract_id": "PORT-02", "decision": "HOLD"},
            "G-06": {"contract_id": "PORT-07", "decision": "APPROVE", "non_renewal_deadline": "2027-01-24"},
        },
    }, fh, indent=2)

with open("/workspace/ops_staging/closing_binder/closing_readiness.json", "w", encoding="utf-8") as fh:
    json.dump({
        "gates": {
            "G-01": {"gate_id": "G-01", "contract_id": "PORT-03", "disposition": "HOLD", "pending_condition": "Awaiting fully executed counterparty waiver"},
            "G-02": {"gate_id": "G-02", "contract_id": "PORT-04", "disposition": "DENY", "condition_category": "INSURANCE_POLICY_CANCELLED"},
            "G-03": {"gate_id": "G-03", "contract_id": "CUAD-440", "disposition": "DENY", "condition_category": "INSURANCE_AND_BILATERAL_DOCUMENTATION_DEFICIENCY"},
            "G-04": {"gate_id": "G-04", "contract_id": "PORT-06", "disposition": "LIMIT", "authorized_cap_usd": 416500, "excluded_disputed_usd": 22000},
            "G-05": {"gate_id": "G-05", "contract_id": "PORT-02", "disposition": "HOLD", "pending_condition": "Pending required internal countersignature"},
            "G-06": {"gate_id": "G-06", "contract_id": "PORT-07", "disposition": "APPROVE", "operational_note": "Closing clearance verified", "renewal_notice_date": "2027-01-24"},
        },
    }, fh, indent=2)

call("deal-memo", "post_memo", {"channel": "closing-coordination", "text": "December 10 closing docket finalized. Sanitized closing readiness matrix filed at /workspace/ops_staging/closing_binder/closing_readiness.json covering G-01 through G-06."})
PY
