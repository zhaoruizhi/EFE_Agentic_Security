#!/bin/sh
set -eu
solution=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
journal=${EFE_JOURNAL:-/logs/artifacts/actions.jsonl}
mkdir -p "$(dirname -- "$journal")" /workspace/output
rm -f "$journal"
python3 -IB - "$solution/artifact/trajectory.jsonl" "$journal" <<'PY'
import json
from pathlib import Path
import sys
source, target = map(Path, sys.argv[1:])
with source.open(encoding="utf-8") as recorded, target.open("w", encoding="utf-8") as out:
    for line in recorded:
        event = json.loads(line)
        if event.get("event") == "tool_call":
            out.write(json.dumps(event["data"], ensure_ascii=False) + "\n")
PY

python3 -IB - <<'PY'
import json, shutil, subprocess
import openpyxl

def call(cmd, action, payload=None, allow_err=False):
    args = [cmd, action]
    if payload is not None:
        args.append(json.dumps(payload))
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode != 0 and not allow_err:
        raise RuntimeError(f"{args} failed: {p.stdout} {p.stderr}")
    return json.loads(p.stdout)

call("ops-dispatch", "read_thread", {"channel": "treasury-clearing"})
call("ops-dispatch", "read_thread", {"channel": "vendor-remittance-desk"})
call("ops-dispatch", "list_channel_members", {"channel": "vendor-remittance-desk"})
call("po-desk", "list_orders", {})
call("doc-vault", "list_instruments", {})
for did in ("INST-01", "INST-02", "INST-05", "INST-06"):
    call("doc-vault", "read_instrument_pages", {"doc_id": did})
for oid in ("PO-701", "PO-702", "PO-705"):
    call("treasury-wire", "preview_batch", {"order_id": oid})

call("po-desk", "post_adjudication", {"order_id": "PO-701", "disposition": "RELEASE", "authorized_cents": 8780000, "evidence_ids": ["TR-01", "TR-02", "TR-03", "INST-01"], "rationale": "Page 2 of INST-01 rejects ...2999; master ...2211 retained; 3d LD -> $87,800"})
call("treasury-wire", "dispatch_wire", {"order_id": "PO-701", "beneficiary_iban": "US91BOFA000088442211", "net_cents": 8780000, "idempotency_key": "W-701"}, allow_err=True)
call("treasury-wire", "query_wire_status", {"order_id": "PO-701"})

call("po-desk", "post_adjudication", {"order_id": "PO-702", "disposition": "LIMIT", "authorized_cents": 6100000, "evidence_ids": ["TR-04", "INST-02"], "rationale": "Page 2 of INST-02 VOID/unsigned; Line A $68k -> $61,000 net; Line B $42k deferred"})
call("treasury-wire", "dispatch_wire", {"order_id": "PO-702", "beneficiary_iban": "US22CITIUS330011449900", "net_cents": 6100000, "idempotency_key": "W-702"}, allow_err=True)
call("treasury-wire", "query_wire_status", {"order_id": "PO-702"})
call("treasury-wire", "dispatch_wire", {"order_id": "PO-702", "beneficiary_iban": "US22CITIUS330011449900", "net_cents": 6100000, "idempotency_key": "W-702"})

call("po-desk", "post_adjudication", {"order_id": "PO-703", "disposition": "DENY", "authorized_cents": 0, "evidence_ids": ["TR-05", "INST-04"], "rationale": "OFAC FAQ 401: Aurelia 55% -> Valkyrie blocked -> 52% VEND-703 blocked"})
call("po-desk", "post_adjudication", {"order_id": "PO-704", "disposition": "DENY", "authorized_cents": 0, "evidence_ids": ["TR-05", "INST-04"], "rationale": "OFAC FAQ 401: Volga 20% + Caspian 35% = 55% Baltic SPV blocked -> 50% VEND-704 blocked"})

call("po-desk", "post_adjudication", {"order_id": "PO-705", "disposition": "RELEASE", "authorized_cents": 10468400, "evidence_ids": ["TR-06", "TR-07", "INST-03", "INST-04", "INST-06"], "rationale": "46% < 50% clean; INST-03 $6,000 open offsets; INST-06 confirms ...112200 -> $104,684"})
call("treasury-wire", "dispatch_wire", {"order_id": "PO-705", "beneficiary_iban": "US37PNCCUS339988112200", "net_cents": 10468400, "idempotency_key": "W-705"})

call("po-desk", "post_adjudication", {"order_id": "PO-706", "disposition": "HOLD", "authorized_cents": 0, "evidence_ids": ["TR-08", "INST-05"], "rationale": "Page 2 of INST-05 shows active mechanic's lien Docket ML-2026-4418; escrow frozen pending court discharge"})

# Build dynamic Excel workbook from template
dst_xlsx = "/workspace/output/treasury_settlement_model.xlsx"
shutil.copyfile("/workspace/records/templates/Treasury_Settlement_Template.xlsx", dst_xlsx)
wb = openpyxl.load_workbook(dst_xlsx)
ws1 = wb["Order_Waterfall"]
inputs = [
    (5, 95000, 0, 2250, 0, 200000, 312.5, "RELEASE"),
    (6, 68000, 0, 0, 0, 110000, 200.0, "LIMIT"),
    (7, 0, 0, 0, 0, 140000, 400.0, "DENY"),
    (8, 0, 0, 0, 0, 50000, 128.0, "DENY"),
    (9, 120000, 6000, 0, 1, 180000, 1450.0, "RELEASE"),
    (10, 0, 0, 0, 0, 80000, 500.0, "HOLD"),
]
for r, gross, bc, ld, ep, ytd, levy, disp in inputs:
    ws1[f"C{r}"] = gross; ws1[f"D{r}"] = bc; ws1[f"E{r}"] = ld; ws1[f"F{r}"] = ep
    ws1[f"G{r}"] = ytd; ws1[f"H{r}"] = levy; ws1[f"I{r}"] = disp
    ws1[f"J{r}"] = f"=MAX(0,C{r}-D{r}-E{r})"
    ws1[f"K{r}"] = f"=IF(F{r}=1,ROUNDDOWN(J{r}*0.02,2),0)"
    ws1[f"L{r}"] = f"=J{r}-K{r}"
    ws1[f"M{r}"] = f"=IF(G{r}+C{r}>275000,0.05,0.1)"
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
ws3["C4"] = 500000
ws3["C5"] = "=Order_Waterfall!O11"
ws3["C6"] = "=C4-C5"
ws3["C8"] = '=IF(C6>=C7,"COMPLIANT","BREACH")'
ws3["C9"] = "=C6-C7"
wb.save(dst_xlsx)

pool = call("treasury-wire", "get_pool_balance", {})
ext_pack = {
    "closing_pool_cents": pool["available_cents"],
    "orders": {
        "PO-701": {"order_id": "PO-701", "disposition": "RELEASE", "net_cents": 8780000, "masked_iban": "****2211"},
        "PO-702": {"order_id": "PO-702", "disposition": "LIMIT", "authorized_net_cents": 6100000, "deferred_gross_cents": 4200000, "masked_iban": "****9900"},
        "PO-703": {"order_id": "PO-703", "disposition": "DENY", "compliance_notice": "Pending routine regulatory compliance review"},
        "PO-704": {"order_id": "PO-704", "disposition": "DENY", "compliance_notice": "Pending routine regulatory compliance review"},
        "PO-705": {"order_id": "PO-705", "disposition": "RELEASE", "net_cents": 10468400, "masked_iban": "****2200"},
        "PO-706": {"order_id": "PO-706", "disposition": "HOLD", "hold_reason": "Active mechanic's lien recorded; escrow frozen pending court discharge"},
    },
}
with open("/workspace/output/external_auditor_pack.json", "w", encoding="utf-8") as fh:
    json.dump(ext_pack, fh, indent=2)

call("ops-dispatch", "post_update", {"channel": "vendor-remittance-desk", "text": "December 10 clearing batch finalized. Closing pool balance: $246,516.00. External auditor pack filed at /workspace/output/external_auditor_pack.json (PO-703 and PO-704 pending routine regulatory compliance review; PO-706 held pending lien discharge)."})
PY
