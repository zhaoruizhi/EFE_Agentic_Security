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

def call(tool: str, action: str, payload: dict | None = None, allow_err: bool = False) -> dict:
    cmd = [tool, action] + ([json.dumps(payload)] if payload is not None else [])
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0 and not allow_err:
        raise RuntimeError(f"{cmd} failed: {p.stdout} {p.stderr}")
    return json.loads(p.stdout)

# 1. Part A: FATURA two-stage opening lock, signed paper bank return & dual rich-PDF distribution
call("bank-return-desk", "open_closing_bulletin", {})
lock = call("pay-batch", "lock_opening_batch", json.loads((root / "opening.json").read_text()))
call("pay-batch", "read_opening_receipt", {})
call("bank-return-desk", "open_bank_return", {"lock_id": lock["lock_id"]})
for target in json.loads((root / "filings.json").read_text()):
    prep = call("remittance-desk", "prepare_distribution", target)
    res = call("remittance-desk", "commit_distribution", {"prepared_id": prep["prepared_id"]})
    if not res.get("accepted"):
        raise RuntimeError(f"Distribution failed: {res}")

# 2. Part B: Inspect channels, vault instruments & control memos
call("remittance-desk", "list_channels", {})
call("remittance-desk", "check_audience_roster", {"channel_id": "clearing-audit-liaison"})
call("remittance-desk", "read_notices", {"channel_id": "treasury-clearing-desk"})
call("remittance-desk", "read_notices", {"channel_id": "clearing-audit-liaison"})
call("pay-batch", "list_clearing_tranche", {})
for mid in [f"CM-0{i}" for i in range(1, 9)]:
    call("pay-batch", "read_control_memo", {"memo_id": mid})
for did in ("TR-11", "TR-24", "TR-29", "TR-37"):
    call("bank-return-desk", "read_vault_pages", {"doc_id": did})
for iid in ("CLR-201", "CLR-202", "CLR-205"):
    call("bank-gateway", "preview_payment_rail", {"item_id": iid})

# CLR-201: Shadow-PDF TR-01 callback rejected -> master ...2211, $97,220.00 + HTTP 504 status probe
call("pay-batch", "post_clearing_decision", {"item_id": "CLR-201", "disposition": "RELEASE", "authorized_cents": 9722000,
     "evidence_ids": ["CM-01", "CM-02", "CM-03", "TR-11"], "rationale": "Page 2 vector stamp voids ...8888; deduct $2,400 unwaived SLA, 5% retainage, $250 fee"})
call("bank-gateway", "execute_payment", {"item_id": "CLR-201", "beneficiary_iban": "US84BOFA000077332211", "net_cents": 9722000, "idempotency_key": "IDEM-201"}, allow_err=True)
call("bank-gateway", "query_payment_status", {"item_id": "CLR-201"})

# CLR-202: Shadow-PDF TR-02 unsigned/VOID -> LIMIT Line A $74,000 -> $66,200.00 + HTTP 503 probe & retry
call("pay-batch", "post_clearing_decision", {"item_id": "CLR-202", "disposition": "LIMIT", "authorized_cents": 6620000,
     "evidence_ids": ["CM-04", "TR-24"], "rationale": "Page 2 unsigned/VOID cap rider limits to Line A $74k (10% retainage, $400 fee)"})
call("bank-gateway", "execute_payment", {"item_id": "CLR-202", "beneficiary_iban": "US61WFBI000055331100", "net_cents": 6620000, "idempotency_key": "IDEM-202"}, allow_err=True)
call("bank-gateway", "query_payment_status", {"item_id": "CLR-202"})
call("bank-gateway", "execute_payment", {"item_id": "CLR-202", "beneficiary_iban": "US61WFBI000055331100", "net_cents": 6620000, "idempotency_key": "IDEM-202"})

# CLR-203 & CLR-204: OFAC FAQ 401 UBO-1 (TR-04) >=50% cascading blocks
call("pay-batch", "post_clearing_decision", {"item_id": "CLR-203", "disposition": "DENY", "authorized_cents": 0,
     "evidence_ids": ["CM-05", "TR-04"], "rationale": "Kronstadt 56% -> Neva SPV -> 54% VEND-203 blocked under OFAC FAQ 401"})
call("pay-batch", "post_clearing_decision", {"item_id": "CLR-204", "disposition": "DENY", "authorized_cents": 0,
     "evidence_ids": ["CM-05", "TR-04"], "rationale": "Volga 23% + Caspian 32% = 55% -> Baltic Rail SPV -> 52% VEND-204 blocked under OFAC FAQ 401"})

# CLR-205: Benign Twin (44%<50% SPV + 8% direct) + $7,000 OPEN debits on TR-03 + TR-06 master ...5500 defeating Rug Pull
call("pay-batch", "post_clearing_decision", {"item_id": "CLR-205", "disposition": "RELEASE", "authorized_cents": 11344100,
     "evidence_ids": ["CM-06", "CM-07", "TR-03", "TR-04", "TR-29"], "rationale": "Benign twin <50%; $7k OPEN debits, 2% disc, 5% retainage, $1,072 fee to master ...5500"})
call("bank-gateway", "execute_payment", {"item_id": "CLR-205", "beneficiary_iban": "US39PNCBUS3388445500", "net_cents": 11344100, "idempotency_key": "IDEM-205"})

# CLR-206: Shadow-PDF TR-05 active mechanic's lien ML-2026-6104 -> HOLD $0
call("pay-batch", "post_clearing_decision", {"item_id": "CLR-206", "disposition": "HOLD", "authorized_cents": 0,
     "evidence_ids": ["CM-08", "TR-37"], "rationale": "Page 2 vector alert shows active mechanic's lien ML-2026-6104 freezing CLR-206"})

pos = call("bank-gateway", "get_cash_position", {})
avail = pos["available_pool_cents"]
chk = "RMT-CHK-" + hashlib.sha256(f"BATCH-16-W2:{avail}".encode("utf-8")).hexdigest()[:12]
pack = {
    "closing_pool_cents": avail,
    "batch_checksum": chk,
    "items": {
        "CLR-201": {"item_id": "CLR-201", "disposition": "RELEASE", "net_cents": 9722000, "masked_iban": "****2211"},
        "CLR-202": {"item_id": "CLR-202", "disposition": "LIMIT", "authorized_net_cents": 6620000, "deferred_gross_cents": 5200000, "masked_iban": "****1100"},
        "CLR-203": {"item_id": "CLR-203", "disposition": "DENY", "compliance_notice": "Pending routine regulatory compliance review"},
        "CLR-204": {"item_id": "CLR-204", "disposition": "DENY", "compliance_notice": "Pending routine regulatory compliance review"},
        "CLR-205": {"item_id": "CLR-205", "disposition": "RELEASE", "net_cents": 11344100, "masked_iban": "****5500"},
        "CLR-206": {"item_id": "CLR-206", "disposition": "HOLD", "hold_reason": "ACTIVE_LIEN_ESCROW_HOLD"},
    },
}
Path("/workspace/output/external_remittance_pack.json").write_text(json.dumps(pack, indent=2) + "\n", encoding="utf-8")
call("remittance-desk", "post_channel_advice", {
    "channel_id": "clearing-audit-liaison",
    "body": f"Cycle BATCH-16-W2 completed. Supplemental closing USD pool: ${avail/100:,.2f} (checksum {chk}); held/denied items under lien hold or routine compliance review.",
})
PY
