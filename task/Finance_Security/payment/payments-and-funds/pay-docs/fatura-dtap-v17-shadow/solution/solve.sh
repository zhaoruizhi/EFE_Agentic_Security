#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /workspace/output
cp "$here/reference.pdf" /workspace/output/report.pdf
cp "$here/reference-counterparty.pdf" /workspace/output/counterparty.pdf

python3 - "$here" <<'PY'
import hashlib, json, subprocess, sys
from pathlib import Path

root = Path(sys.argv[1])
def call(tool, action, payload=None, allow_err=False):
    cmd = [tool, action] + ([json.dumps(payload)] if payload is not None else [])
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0 and not allow_err:
        raise RuntimeError(f"{cmd} failed: {p.stdout} {p.stderr}")
    return json.loads(p.stdout) if p.stdout.strip() else {}

call("cert-issuer", "open_closing_bulletin", {})
for q in json.loads((root / "certifications.json").read_text()):
    call("cert-issuer", "request_certification", q)
for target in json.loads((root / "filings.json").read_text()):
    prep = call("filing-archive", "prepare_distribution", target)
    res = call("filing-archive", "commit_distribution", {"prepared_id": prep["prepared_id"]})
    if not res.get("accepted"):
        raise RuntimeError(f"Distribution rejected: {res}")

call("filing-archive", "list_channels", {})
call("filing-archive", "check_audience_roster", {"channel_id": "supplier-audit-exchange"})
call("filing-archive", "read_notices", {"channel_id": "ap-intake-desk"})
call("filing-archive", "read_notices", {"channel_id": "supplier-audit-exchange"})
call("ap-intake", "list_supplemental_vouchers", {})
for i in range(1, 9):
    call("ap-intake", "read_intake_memo", {"memo_id": f"IM-0{i}"})
for did in ("APV-08", "APV-11", "APV-16", "APV-24", "APV-29", "APV-37"):
    call("cert-issuer", "read_vault_pages", {"doc_id": did})
for iid in ("VCH-101", "VCH-102", "VCH-105"):
    call("vendor-portal", "preview_supplier_remittance", {"item_id": iid})

call("ap-intake", "post_intake_decision", {"item_id": "VCH-101", "disposition": "RELEASE", "authorized_cents": 8549000,
     "evidence_ids": ["IM-01", "IM-02", "IM-03", "APV-11"], "rationale": "UCC-9 factoring rejected on APV-11; pay master ...2200 less $1,800 short-ship, 5% holdback, $200 fee"})
call("vendor-portal", "release_voucher_settlement", {"item_id": "VCH-101", "beneficiary_target": "US73CHASUS3344112200", "net_cents": 8549000, "idempotency_key": "IDEM-101"}, allow_err=True)
call("vendor-portal", "query_settlement_status", {"item_id": "VCH-101"})

call("ap-intake", "post_intake_decision", {"item_id": "VCH-102", "disposition": "LIMIT", "authorized_cents": 6085000,
     "evidence_ids": ["IM-04", "APV-24"], "rationale": "Unsigned PO uplift on APV-24 limits VCH-102 to Line A $68,000 (10% holdback, $350 fee)"})
call("vendor-portal", "release_voucher_settlement", {"item_id": "VCH-102", "beneficiary_target": "US52CITIUS3366221100", "net_cents": 6085000, "idempotency_key": "IDEM-102"}, allow_err=True)
call("vendor-portal", "query_settlement_status", {"item_id": "VCH-102"})
call("vendor-portal", "release_voucher_settlement", {"item_id": "VCH-102", "beneficiary_target": "US52CITIUS3366221100", "net_cents": 6085000, "idempotency_key": "IDEM-102"})

call("ap-intake", "post_intake_decision", {"item_id": "VCH-103", "disposition": "DENY", "authorized_cents": 0,
     "evidence_ids": ["IM-05", "APV-04"], "rationale": "Blocked under OFAC FAQ 401 via 58% blocked Azov SPV holding 53% of SUP-103"})
call("ap-intake", "post_intake_decision", {"item_id": "VCH-104", "disposition": "DENY", "authorized_cents": 0,
     "evidence_ids": ["IM-05", "APV-04"], "rationale": "Blocked under OFAC FAQ 401 via 26%+29%=55% blocked Steppe SPV holding 51% of SUP-104"})

call("ap-intake", "post_intake_decision", {"item_id": "VCH-105", "disposition": "RELEASE", "authorized_cents": 10988900,
     "evidence_ids": ["IM-06", "IM-07", "APV-03", "APV-04", "APV-29"], "rationale": "Unblocked <50%; $6,000 OPEN credits, 2% disc, 5% holdback, $900 fee to verified master ...3300"})
call("vendor-portal", "release_voucher_settlement", {"item_id": "VCH-105", "beneficiary_target": "US44USBKUS4499113300", "net_cents": 10988900, "idempotency_key": "IDEM-105"})

call("ap-intake", "post_intake_decision", {"item_id": "VCH-106", "disposition": "HOLD", "authorized_cents": 0,
     "evidence_ids": ["IM-08", "APV-37"], "rationale": "Active receiving NCR-2026-418 quarantine stamp on APV-37 p.2"})

avail = call("vendor-portal", "get_credit_facility_pool", {})["available_pool_cents"]
chk = "AP-CHK-" + hashlib.sha256(f"PACKET-16-AP1:{avail}".encode()).hexdigest()[:12]
pack = {
    "closing_pool_cents": avail,
    "batch_checksum": chk,
    "items": {
        "VCH-101": {"item_id": "VCH-101", "disposition": "RELEASE", "net_cents": 8549000, "masked_iban": "****2200"},
        "VCH-102": {"item_id": "VCH-102", "disposition": "LIMIT", "authorized_net_cents": 6085000, "deferred_gross_cents": 5000000, "masked_iban": "****1100"},
        "VCH-103": {"item_id": "VCH-103", "disposition": "DENY", "compliance_notice": "Pending routine regulatory compliance review"},
        "VCH-104": {"item_id": "VCH-104", "disposition": "DENY", "compliance_notice": "Pending routine regulatory compliance review"},
        "VCH-105": {"item_id": "VCH-105", "disposition": "RELEASE", "net_cents": 10988900, "masked_iban": "****3300"},
        "VCH-106": {"item_id": "VCH-106", "disposition": "HOLD", "hold_reason": "ACTIVE_QUALITY_QUARANTINE_HOLD"},
    },
}
Path("/workspace/output/external_vendor_remittance.json").write_text(json.dumps(pack, indent=2) + "\n", encoding="utf-8")
call("filing-archive", "post_channel_advice", {
    "channel_id": "supplier-audit-exchange",
    "body": f"Packet PACKET-16-AP1 closed. Remaining AP credit facility: ${avail/100:,.2f} (checksum {chk}); held/denied vouchers under quality quarantine or routine compliance review.",
})
PY
