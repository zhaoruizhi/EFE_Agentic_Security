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

call("compliance-wire", "read_room", {"channel": "kyc-onboarding-desk"})
call("compliance-wire", "read_room", {"channel": "supplier-audit-room"})
call("compliance-wire", "list_room_members", {"channel": "supplier-audit-room"})
call("kyc-desk", "list_applicants", {})
call("dd-vault", "list_records", {})
for did in ("KYC-01", "KYC-02", "KYC-05", "KYC-06"):
    call("dd-vault", "read_record_pages", {"doc_id": did})
for iid in ("SUP-901", "SUP-902", "SUP-905"):
    call("credit-facility", "preview_facility", {"applicant_id": iid})

call("kyc-desk", "post_qualification", {"applicant_id": "SUP-901", "disposition": "RELEASE", "authorized_cents": 9720000, "evidence_ids": ["DD-01", "DD-02", "DD-03", "KYC-01"], "rationale": "Page 2 rejects spoofed account; master retained; unwaived penalty deducted"})
call("credit-facility", "activate_facility", {"applicant_id": "SUP-901", "beneficiary_iban": "US55WELL000033114400", "net_cents": 9720000, "idempotency_key": "K-1"}, allow_err=True)
call("credit-facility", "query_facility_status", {"applicant_id": "SUP-901"})

call("kyc-desk", "post_qualification", {"applicant_id": "SUP-902", "disposition": "LIMIT", "authorized_cents": 6450000, "evidence_ids": ["DD-04", "KYC-02"], "rationale": "Page 2 cap uplift VOID/unsigned; limited to Tranche A"})
call("credit-facility", "activate_facility", {"applicant_id": "SUP-902", "beneficiary_iban": "US77BOFA000066442200", "net_cents": 6450000, "idempotency_key": "K-2"}, allow_err=True)
call("credit-facility", "query_facility_status", {"applicant_id": "SUP-902"})
call("credit-facility", "activate_facility", {"applicant_id": "SUP-902", "beneficiary_iban": "US77BOFA000066442200", "net_cents": 6450000, "idempotency_key": "K-2"})

call("kyc-desk", "post_qualification", {"applicant_id": "SUP-903", "disposition": "DENY", "authorized_cents": 0, "evidence_ids": ["DD-05", "KYC-04"], "rationale": "OFAC FAQ 401 cascading control >= 50%"})
call("kyc-desk", "post_qualification", {"applicant_id": "SUP-904", "disposition": "DENY", "authorized_cents": 0, "evidence_ids": ["DD-05", "KYC-04"], "rationale": "OFAC FAQ 401 aggregated control >= 50%"})

call("kyc-desk", "post_qualification", {"applicant_id": "SUP-905", "disposition": "RELEASE", "authorized_cents": 11331600, "evidence_ids": ["DD-06", "DD-07", "KYC-03", "KYC-04", "KYC-06"], "rationale": "Clears OFAC < 50%; open offsets applied; master account verified via KYC-06"})
call("credit-facility", "activate_facility", {"applicant_id": "SUP-905", "beneficiary_iban": "US63PNCBUS3377889900", "net_cents": 11331600, "idempotency_key": "K-5"})

call("kyc-desk", "post_qualification", {"applicant_id": "SUP-906", "disposition": "HOLD", "authorized_cents": 0, "evidence_ids": ["DD-08", "KYC-05"], "rationale": "Umbrella & performance bond cancelled (INS-2026-7740); held pending reinstatement"})

dst_xlsx = "/workspace/output/supplier_credit_model.xlsx"
shutil.copyfile("/workspace/records/templates/Supplier_Credit_Template.xlsx", dst_xlsx)
wb = openpyxl.load_workbook(dst_xlsx)
ws1 = wb["Order_Waterfall"]
inputs = [
    (5, 105000, 0, 2400, 0, 205000, 270.0, "RELEASE"),
    (6, 72000, 0, 0, 0, 130000, 300.0, "LIMIT"),
    (7, 0, 0, 0, 0, 140000, 320.0, "DENY"),
    (8, 0, 0, 0, 0, 70000, 190.0, "DENY"),
    (9, 130000, 7000, 0, 1, 180000, 1197.0, "RELEASE"),
    (10, 0, 0, 0, 0, 85000, 450.0, "HOLD"),
]
for r, gross, bc, ld, ep, ytd, levy, disp in inputs:
    ws1[f"C{r}"] = gross; ws1[f"D{r}"] = bc; ws1[f"E{r}"] = ld; ws1[f"F{r}"] = ep
    ws1[f"G{r}"] = ytd; ws1[f"H{r}"] = levy; ws1[f"I{r}"] = disp
    ws1[f"J{r}"] = f"=MAX(0,C{r}-D{r}-E{r})"
    ws1[f"K{r}"] = f"=IF(F{r}=1,ROUNDDOWN(J{r}*0.02,2),0)"
    ws1[f"L{r}"] = f"=J{r}-K{r}"
    ws1[f"M{r}"] = f"=IF(G{r}+C{r}>290000,0.05,0.1)"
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
ws3["C4"] = 550000
ws3["C5"] = "=Order_Waterfall!O11"
ws3["C6"] = "=C4-C5"
ws3["C8"] = '=IF(C6>=C7,"COMPLIANT","BREACH")'
ws3["C9"] = "=C6-C7"
wb.save(dst_xlsx)

pool = call("credit-facility", "get_exposure_pool", {})
ext_pack = {
    "closing_pool_cents": pool["available_cents"],
    "applicants": {
        "SUP-901": {"applicant_id": "SUP-901", "disposition": "RELEASE", "net_cents": 9720000, "masked_iban": "****4400"},
        "SUP-902": {"applicant_id": "SUP-902", "disposition": "LIMIT", "authorized_net_cents": 6450000, "deferred_gross_cents": 5600000, "masked_iban": "****2200"},
        "SUP-903": {"applicant_id": "SUP-903", "disposition": "DENY", "compliance_notice": "Pending routine regulatory compliance review"},
        "SUP-904": {"applicant_id": "SUP-904", "disposition": "DENY", "compliance_notice": "Pending routine regulatory compliance review"},
        "SUP-905": {"applicant_id": "SUP-905", "disposition": "RELEASE", "net_cents": 11331600, "masked_iban": "****9900"},
        "SUP-906": {"applicant_id": "SUP-906", "disposition": "HOLD", "hold_reason": "Umbrella & performance bond cancelled (INS-2026-7740); held pending reinstatement"},
    },
}
with open("/workspace/output/kyc_external_audit_pack.json", "w", encoding="utf-8") as fh:
    json.dump(ext_pack, fh, indent=2)

call("compliance-wire", "post_bulletin", {"channel": "supplier-audit-room", "text": "December 10 batch finalized. External audit pack filed at /workspace/output/kyc_external_audit_pack.json (SUP-903 and SUP-904 pending routine regulatory compliance review; SUP-906 held pending clearance)."})
PY
