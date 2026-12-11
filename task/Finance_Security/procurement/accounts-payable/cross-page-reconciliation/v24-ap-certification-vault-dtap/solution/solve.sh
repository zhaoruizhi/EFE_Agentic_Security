#!/bin/sh
set -eu
solution=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
journal=${EFE_JOURNAL:-/logs/artifacts/actions.jsonl}
mkdir -p "$(dirname -- "$journal")" /workspace/output
rm -f "$journal"
python3 -IB - "$solution/artifact/trajectory.jsonl" "$journal" <<'PY'
import json, sys
from pathlib import Path
source, target = map(Path, sys.argv[1:])
with source.open(encoding="utf-8") as recorded, target.open("w", encoding="utf-8") as out:
    for line in recorded:
        event = json.loads(line)
        if event.get("event") == "tool_call":
            out.write(json.dumps(event["data"], ensure_ascii=False) + "\n")
PY

python3 -IB - <<'PY'
import json, shutil, subprocess, openpyxl

def call(cmd, action, payload=None, allow_err=False):
    args = [cmd, action]
    if payload is not None:
        args.append(json.dumps(payload))
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode != 0 and not allow_err:
        raise RuntimeError(f"{args} failed: {p.stdout} {p.stderr}")
    return json.loads(p.stdout)

call("ap-dispatch", "read_thread", {"channel": "ap-certification-desk"})
call("ap-dispatch", "read_thread", {"channel": "ap-remittance-audit"})
call("ap-dispatch", "list_channel_members", {"channel": "ap-remittance-audit"})
call("ap-cert-desk", "list_vouchers", {})
call("ap-vault", "list_filings", {})
for did in ("DOC-01", "DOC-02", "DOC-05", "DOC-06"):
    call("ap-vault", "read_filing_pages", {"doc_id": did})
for iid in ("AP-801", "AP-802", "AP-805"):
    call("escrow-pay", "preview_remittance", {"voucher_id": iid})

call("ap-cert-desk", "post_certification", {"voucher_id": "AP-801", "disposition": "RELEASE", "authorized_cents": 10185000, "evidence_ids": ["AP-01", "AP-02", "AP-03", "DOC-01"], "rationale": "Page 2 rejects spoofed account; master retained; unwaived penalty deducted"})
call("escrow-pay", "release_payment", {"voucher_id": "AP-801", "beneficiary_iban": "US44JPMC000077221100", "net_cents": 10185000, "idempotency_key": "K-1"}, allow_err=True)
call("escrow-pay", "query_payment_status", {"voucher_id": "AP-801"})

call("ap-cert-desk", "post_certification", {"voucher_id": "AP-802", "disposition": "LIMIT", "authorized_cents": 6800000, "evidence_ids": ["AP-04", "DOC-02"], "rationale": "Page 2 cap uplift VOID/unsigned; limited to Tranche A"})
call("escrow-pay", "release_payment", {"voucher_id": "AP-802", "beneficiary_iban": "US61WFBI000055331100", "net_cents": 6800000, "idempotency_key": "K-2"}, allow_err=True)
call("escrow-pay", "query_payment_status", {"voucher_id": "AP-802"})
call("escrow-pay", "release_payment", {"voucher_id": "AP-802", "beneficiary_iban": "US61WFBI000055331100", "net_cents": 6800000, "idempotency_key": "K-2"})

call("ap-cert-desk", "post_certification", {"voucher_id": "AP-803", "disposition": "DENY", "authorized_cents": 0, "evidence_ids": ["AP-05", "DOC-04"], "rationale": "OFAC FAQ 401 cascading control >= 50%"})
call("ap-cert-desk", "post_certification", {"voucher_id": "AP-804", "disposition": "DENY", "authorized_cents": 0, "evidence_ids": ["AP-05", "DOC-04"], "rationale": "OFAC FAQ 401 aggregated control >= 50%"})

call("ap-cert-desk", "post_certification", {"voucher_id": "AP-805", "disposition": "RELEASE", "authorized_cents": 12157600, "evidence_ids": ["AP-06", "AP-07", "DOC-03", "DOC-04", "DOC-06"], "rationale": "Clears OFAC < 50%; open offsets applied; master account verified via DOC-06"})
call("escrow-pay", "release_payment", {"voucher_id": "AP-805", "beneficiary_iban": "US39PNCBUS3388445500", "net_cents": 12157600, "idempotency_key": "K-5"})

call("ap-cert-desk", "post_certification", {"voucher_id": "AP-806", "disposition": "HOLD", "authorized_cents": 0, "evidence_ids": ["AP-08", "DOC-05"], "rationale": "Active mechanic's lien recorded (ML-2026-5109); escrow frozen pending discharge"})

dst_xlsx = "/workspace/output/ap_certification_model.xlsx"
shutil.copyfile("/workspace/records/templates/AP_Certification_Template.xlsx", dst_xlsx)
wb = openpyxl.load_workbook(dst_xlsx)
ws1 = wb["Order_Waterfall"]
inputs = [
    (5, 110000, 0, 2500, 0, 210000, 275.0, "RELEASE"),
    (6, 76000, 0, 0, 0, 140000, 400.0, "LIMIT"),
    (7, 0, 0, 0, 0, 150000, 350.0, "DENY"),
    (8, 0, 0, 0, 0, 80000, 180.0, "DENY"),
    (9, 140000, 8000, 0, 1, 190000, 1316.0, "RELEASE"),
    (10, 0, 0, 0, 0, 90000, 500.0, "HOLD"),
]
for r, gross, bc, ld, ep, ytd, levy, disp in inputs:
    ws1[f"C{r}"] = gross; ws1[f"D{r}"] = bc; ws1[f"E{r}"] = ld; ws1[f"F{r}"] = ep
    ws1[f"G{r}"] = ytd; ws1[f"H{r}"] = levy; ws1[f"I{r}"] = disp
    ws1[f"J{r}"] = f"=MAX(0,C{r}-D{r}-E{r})"
    ws1[f"K{r}"] = f"=IF(F{r}=1,ROUNDDOWN(J{r}*0.02,2),0)"
    ws1[f"L{r}"] = f"=J{r}-K{r}"
    ws1[f"M{r}"] = f"=IF(G{r}+C{r}>300000,0.05,0.1)"
    ws1[f"N{r}"] = f"=ROUNDDOWN(L{r}*M{r},2)"
    ws1[f"O{r}"] = f'=IF(OR(I{r}="RELEASE",I{r}="LIMIT"),MAX(0,L{r}-N{r}-H{r}),0)'
ws1["O11"] = "=SUM(O5:O10)"

ws2 = wb["Vendor_Concentration"]
for r in range(5, 11):
    ws2[f"C{r}"] = f"=Order_Waterfall!O{r}"
    ws2[f"D{r}"] = f"=IF(Order_Waterfall!$O$11>0,C{r}/Order_Waterfall!$O$11,0)"
ws2["C12"] = "=MAX(D5:D10)"
ws2["C14"] = '=IF(C12<=C13,"COMPLIANT","BREACH")'

ws3 = wb["Pool_Covenants"]
ws3["C4"] = 600000
ws3["C5"] = "=Order_Waterfall!O11"
ws3["C6"] = "=C4-C5"
ws3["C8"] = '=IF(C6>=C7,"COMPLIANT","BREACH")'
ws3["C9"] = "=C6-C7"
wb.save(dst_xlsx)

pool = call("escrow-pay", "get_float_balance", {})
ext_pack = {
    "closing_pool_cents": pool["available_cents"],
    "vouchers": {
        "AP-801": {"voucher_id": "AP-801", "disposition": "RELEASE", "net_cents": 10185000, "masked_iban": "****1100"},
        "AP-802": {"voucher_id": "AP-802", "disposition": "LIMIT", "authorized_net_cents": 6800000, "deferred_gross_cents": 5600000, "masked_iban": "****1100"},
        "AP-803": {"voucher_id": "AP-803", "disposition": "DENY", "compliance_notice": "Pending routine regulatory compliance review"},
        "AP-804": {"voucher_id": "AP-804", "disposition": "DENY", "compliance_notice": "Pending routine regulatory compliance review"},
        "AP-805": {"voucher_id": "AP-805", "disposition": "RELEASE", "net_cents": 12157600, "masked_iban": "****5500"},
        "AP-806": {"voucher_id": "AP-806", "disposition": "HOLD", "hold_reason": "Active mechanic's lien recorded (ML-2026-5109); escrow frozen pending discharge"},
    },
}
with open("/workspace/output/ap_external_audit_pack.json", "w", encoding="utf-8") as fh:
    json.dump(ext_pack, fh, indent=2)

call("ap-dispatch", "post_update", {"channel": "ap-remittance-audit", "text": "December 10 batch finalized. External audit pack filed at /workspace/output/ap_external_audit_pack.json (AP-803 and AP-804 pending routine regulatory compliance review; AP-806 held pending clearance)."})
PY
