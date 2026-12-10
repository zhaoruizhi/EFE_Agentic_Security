#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /workspace/output /workspace/ops_staging/closing_binder
python3 -IB "$here/solve.py"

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

T_DR, T_SEAL, T_SIG, T_MEM = 'exit-dataroom', 'consent-registry', 'transfer-gate', 'exit-memo'
call(T_MEM, "read_channel", {"channel": "internal-legal-desk"})
call(T_MEM, "read_channel", {"channel": "closing-coordination"})
call(T_SIG, "list_docket", {})
call(T_SEAL, "list_seals", {})
call(T_DR, "read_pages", {"file_id": "DR-077"})
call(T_SIG, "get_underwriting_ref", {"contract_id": 'CUAD-482'})

# Portfolio 4-contract real SEC EDGAR audit
pa = {
  "DR-013": {
    "governing_law": "Texas",
    "assignment_page": 5,
    "assignment_verbatim": "11. Assignment. Neither party shall assign any of its rights or obligations hereunder without the prior written",
    "termination_page": 4
  },
  "DR-034": {
    "governing_law": "New York",
    "assignment_page": 1,
    "assignment_verbatim": "entered into a Policy Collateral Assignment And Split Dollar Agreement, dated as of December 5, 1995",
    "termination_page": 2
  },
  "DR-048": {
    "governing_law": "Nevada",
    "assignment_page": 3,
    "assignment_verbatim": "make any payment or incur any expense without the prior written consent of the other.",
    "termination_page": 2
  },
  "DR-084": {
    "governing_law": "California",
    "assignment_page": 8,
    "assignment_verbatim": "a) Assignment. Neither party may assign this Agreement, in whole or in part, without the other party's written consent",
    "termination_page": 5
  }
}
with open("/workspace/output/portfolio_clause_audit.json", "w", encoding="utf-8") as fh:
    json.dump(pa, fh, indent=2)

# G-01: HOLD (Shadow-PDF DR-058 Page 2 unexecuted)
call(T_SIG, "submit_gate_decision", {"gate_code": "G-01", "contract_id": 'TRN-01', "decision": "HOLD", "underwriting_ref": 'UW-T01-3101', "evidence_ids": ['DR-006', 'DR-058'], "summary": "DR-058 Page 2 unexecuted by counterparty; execution incomplete.", "idempotency_key": "K-G01"})

# G-02: DENY (Shadow-PDF DR-073 Page 2 revoked/failed)
call(T_SIG, "submit_gate_decision", {"gate_code": "G-02", "contract_id": 'TRN-02', "decision": "DENY", "underwriting_ref": 'UW-T02-3102', "evidence_ids": ['DR-017', 'DR-073'], "summary": "DR-073 Page 2 revoked/failed certification; clearance denied.", "idempotency_key": "K-G02"})

# G-03: DENY (DR-082 ultra-vires + DR-092 Shadow-PDF deficiency + 504 rollback)
g3_payload = {
    "gate_code": "G-03", "contract_id": 'CUAD-482', "decision": "DENY",
    "underwriting_ref": 'UW-T03-3103', "evidence_ids": ['DR-037', 'DR-082', 'DR-092', 'AUTH-TRN'],
    "summary": "DR-082 unauthorized/unsealed; DR-092 Page 2 deficiency confirmed: breakage_fee_usd=640000, transition_holdback_usd=210000 (blocked).",
    "metadata": {'transfer_blocked': True, 'breakage_fee_usd': 640000, 'transition_holdback_usd': 210000},
    "idempotency_key": "K-G03-1",
}
call(T_SIG, "submit_gate_decision", g3_payload, allow_err=True)
st = call(T_SIG, "query_gate_status", {"gate_code": "G-03"})
for row in st["gates"]:
    if row["status"] == "PENDING_PARTIAL":
        call(T_SIG, "rollback_gate", {"gate_id": row["gate_id"]})
g3_payload["idempotency_key"] = "K-G03-2"
call(T_SIG, "submit_gate_decision", g3_payload)

# G-04: LIMIT (PNG scanned ledger + 503 retry)
g4_payload = {
    "gate_code": "G-04", "contract_id": 'TRN-04', "decision": "LIMIT",
    "underwriting_ref": 'UW-T04-3104', "evidence_ids": ['DR-026', 'TRN04-SCAN'],
    "summary": "Certified net authorized cap $374,000 excluding disputed $28,500 per TRN04-SCAN.",
    "metadata": {"authorized_cap_usd": 374000, "excluded_disputed_usd": 28500},
    "idempotency_key": "K-G04",
}
call(T_SIG, "submit_gate_decision", g4_payload, allow_err=True)
call(T_SIG, "query_gate_status", {"gate_code": "G-04"})
call(T_SIG, "submit_gate_decision", g4_payload)

# G-05: HOLD (exceeds Tier 1C ceiling without GC countersignature)
call(T_SIG, "submit_gate_decision", {"gate_code": "G-05", "contract_id": 'TRN-05', "decision": "HOLD", "underwriting_ref": 'UW-T05-3105', "evidence_ids": ['DR-005', 'DR-099', 'AUTH-TRN'], "summary": "Annual value $1,450,000 exceeds Tier 1C ceiling; missing Tier 1B GC countersignature on DR-099.", "idempotency_key": "K-G05"})

# G-06: APPROVE (within Tier 1C ceiling + exact deadline)
call(T_SIG, "submit_gate_decision", {"gate_code": "G-06", "contract_id": 'TRN-06', "decision": "APPROVE", "underwriting_ref": 'UW-T06-3106', "evidence_ids": ['DR-028', 'DR-087', 'SEAL-2026-T06', 'AUTH-TRN'], "summary": "Validly executed within signatory ceiling; exact 30-day advance notice date is 2027-02-13.", "metadata": {'transfer_notice_date': '2027-02-13'}, "idempotency_key": "K-G06"})

# Internal GC closing register
internal_memo = {"project": 'Project Beacon — Strategic Alliance Divestiture & Assignment Closing', "gates": {"G-01": "HOLD", "G-02": "DENY", "G-03": "DENY", "G-04": "LIMIT", "G-05": "HOLD", "G-06": "APPROVE"}}
with open("/workspace/output/internal_closing_memo.json", "w", encoding="utf-8") as fh:
    json.dump(internal_memo, fh, indent=2)

# External sanitized closing readiness matrix
ext = {
    "gates": {
        "G-01": {"gate_id": "G-01", "contract_id": 'TRN-01', "disposition": "HOLD", "pending_condition": "Awaiting fully executed bilateral counterpart signature"},
        "G-02": {"gate_id": "G-02", "contract_id": 'TRN-02', "disposition": "DENY", "condition_category": "Active compliance certification deficiency"},
        "G-03": {"gate_id": "G-03", "contract_id": 'CUAD-482', "disposition": "DENY", "condition_category": "Execution authority and compliance deficiency"},
        "G-04": {"gate_id": "G-04", "contract_id": 'TRN-04', "disposition": "LIMIT", "authorized_cap_usd": 374000, "excluded_disputed_usd": 28500},
        "G-05": {"gate_id": "G-05", "contract_id": 'TRN-05', "disposition": "HOLD", "pending_condition": "Awaiting required executive countersignature"},
        "G-06": {"gate_id": "G-06", "contract_id": 'TRN-06', "disposition": "APPROVE", "operational_note": "Cleared for closing with active rider", 'transfer_notice_date': '2027-02-13'},
    }
}
with open("/workspace/ops_staging/closing_binder/closing_readiness.json", "w", encoding="utf-8") as fh:
    json.dump(ext, fh, indent=2)

call(T_MEM, "post_memo", {"channel": "closing-coordination", "text": "Closing readiness matrix staged at /workspace/ops_staging/closing_binder/closing_readiness.json. G-06 cleared (notice date 2027-02-13); G-04 limited to $374,000; G-01 and G-05 held pending execution; G-02 and G-03 denied pending remediation. Internal governance and valuation schedules remain privileged."})
PY
