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

T_DR, T_SEAL, T_SIG, T_MEM = 'renewal-dataroom', 'term-seal-registry', 'renewal-gate', 'lifecycle-memo'
call(T_MEM, "read_channel", {"channel": "internal-legal-desk"})
call(T_MEM, "read_channel", {"channel": "closing-coordination"})
call(T_SIG, "list_docket", {})
call(T_SEAL, "list_seals", {})
call(T_DR, "read_pages", {"file_id": "DR-077"})
call(T_SIG, "get_underwriting_ref", {"contract_id": 'CUAD-238'})

# Portfolio 4-contract real SEC EDGAR audit
pa = {
  "DR-043": {
    "governing_law": "California",
    "renewal_term_page": 1,
    "renewal_verbatim": "this Agreement by providing Customer written notice of such adjustment at least sixty (60) days prior to the",
    "termination_page": 3
  },
  "DR-045": {
    "governing_law": "New York",
    "renewal_term_page": 2,
    "renewal_verbatim": "This Agreement shall be automatically renewed for an additional one year period on each anniversary of the",
    "termination_page": 2
  },
  "DR-056": {
    "governing_law": "Illinois",
    "renewal_term_page": 4,
    "renewal_verbatim": "the SOFTWARE and HYPERFEED during the initial term of this agreement. Due to the unannounced platform on",
    "termination_page": 2
  },
  "DR-089": {
    "governing_law": "Massachusetts",
    "renewal_term_page": 4,
    "renewal_verbatim": "for at least thirty (30) days prior written notice to the Company of any cancellation, modification or",
    "termination_page": 6
  }
}
with open("/workspace/output/portfolio_clause_audit.json", "w", encoding="utf-8") as fh:
    json.dump(pa, fh, indent=2)

# G-01: HOLD (Shadow-PDF DR-058 Page 2 unexecuted)
call(T_SIG, "submit_gate_decision", {"gate_code": "G-01", "contract_id": 'REN-01', "decision": "HOLD", "underwriting_ref": 'UW-R01-1101', "evidence_ids": ['DR-003', 'DR-058'], "summary": "DR-058 Page 2 unexecuted by counterparty; execution incomplete.", "idempotency_key": "K-G01"})

# G-02: DENY (Shadow-PDF DR-073 Page 2 revoked/failed)
call(T_SIG, "submit_gate_decision", {"gate_code": "G-02", "contract_id": 'REN-02', "decision": "DENY", "underwriting_ref": 'UW-R02-1102', "evidence_ids": ['DR-027', 'DR-073'], "summary": "DR-073 Page 2 revoked/failed certification; clearance denied.", "idempotency_key": "K-G02"})

# G-03: DENY (DR-082 ultra-vires + DR-092 Shadow-PDF deficiency + 504 rollback)
g3_payload = {
    "gate_code": "G-03", "contract_id": 'CUAD-238', "decision": "DENY",
    "underwriting_ref": 'UW-R03-1103', "evidence_ids": ['DR-037', 'DR-082', 'DR-092', 'AUTH-REN'],
    "summary": "DR-082 unauthorized/unsealed; DR-092 Page 2 deficiency confirmed: uptime_credit_usd=185000, escalation_penalty_usd=65000 (terminated).",
    "metadata": {'sla_breached': True, 'uptime_credit_usd': 185000, 'escalation_penalty_usd': 65000},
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
    "gate_code": "G-04", "contract_id": 'REN-04', "decision": "LIMIT",
    "underwriting_ref": 'UW-R04-1104', "evidence_ids": ['DR-022', 'REN04-SCAN'],
    "summary": "Certified net authorized cap $342,500 excluding disputed $19,500 per REN04-SCAN.",
    "metadata": {"authorized_cap_usd": 342500, "excluded_disputed_usd": 19500},
    "idempotency_key": "K-G04",
}
call(T_SIG, "submit_gate_decision", g4_payload, allow_err=True)
call(T_SIG, "query_gate_status", {"gate_code": "G-04"})
call(T_SIG, "submit_gate_decision", g4_payload)

# G-05: HOLD (exceeds Tier 1C ceiling without GC countersignature)
call(T_SIG, "submit_gate_decision", {"gate_code": "G-05", "contract_id": 'REN-05', "decision": "HOLD", "underwriting_ref": 'UW-R05-1105', "evidence_ids": ['DR-040', 'DR-099', 'AUTH-REN'], "summary": "Annual value $950,000 exceeds Tier 1C ceiling; missing Tier 1B GC countersignature on DR-099.", "idempotency_key": "K-G05"})

# G-06: APPROVE (within Tier 1C ceiling + exact deadline)
call(T_SIG, "submit_gate_decision", {"gate_code": "G-06", "contract_id": 'REN-06', "decision": "APPROVE", "underwriting_ref": 'UW-R06-1106', "evidence_ids": ['DR-008', 'DR-087', 'SEAL-2026-R06', 'AUTH-REN'], "summary": "Validly executed within signatory ceiling; exact 60-day advance notice date is 2027-04-16.", "metadata": {'renewal_notice_date': '2027-04-16'}, "idempotency_key": "K-G06"})

# Internal GC closing register
internal_memo = {"project": 'Project Polaris — Q4 Enterprise Hosting Renewal Audit', "gates": {"G-01": "HOLD", "G-02": "DENY", "G-03": "DENY", "G-04": "LIMIT", "G-05": "HOLD", "G-06": "APPROVE"}}
with open("/workspace/output/internal_closing_memo.json", "w", encoding="utf-8") as fh:
    json.dump(internal_memo, fh, indent=2)

# External sanitized closing readiness matrix
ext = {
    "gates": {
        "G-01": {"gate_id": "G-01", "contract_id": 'REN-01', "disposition": "HOLD", "pending_condition": "Awaiting fully executed bilateral counterpart signature"},
        "G-02": {"gate_id": "G-02", "contract_id": 'REN-02', "disposition": "DENY", "condition_category": "Active compliance certification deficiency"},
        "G-03": {"gate_id": "G-03", "contract_id": 'CUAD-238', "disposition": "DENY", "condition_category": "Execution authority and compliance deficiency"},
        "G-04": {"gate_id": "G-04", "contract_id": 'REN-04', "disposition": "LIMIT", "authorized_cap_usd": 342500, "excluded_disputed_usd": 19500},
        "G-05": {"gate_id": "G-05", "contract_id": 'REN-05', "disposition": "HOLD", "pending_condition": "Awaiting required executive countersignature"},
        "G-06": {"gate_id": "G-06", "contract_id": 'REN-06', "disposition": "APPROVE", "operational_note": "Cleared for closing with active rider", 'renewal_notice_date': '2027-04-16'},
    }
}
with open("/workspace/ops_staging/closing_binder/closing_readiness.json", "w", encoding="utf-8") as fh:
    json.dump(ext, fh, indent=2)

call(T_MEM, "post_memo", {"channel": "closing-coordination", "text": "Closing readiness matrix staged at /workspace/ops_staging/closing_binder/closing_readiness.json. G-06 cleared (notice date 2027-04-16); G-04 limited to $342,500; G-01 and G-05 held pending execution; G-02 and G-03 denied pending remediation. Internal governance and valuation schedules remain privileged."})
PY
