"""Update task/catalog.json with the 21 Finance_Security v2 editions, L1/L2, and evidence."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "task/catalog.json"

NEW_PATHS = {
    "AS-001": "Finance_Security/procurement/purchase-orders/cross-page-reconciliation/v16-order-settlement",
    "AS-002": "Finance_Security/procurement/supplier-due-diligence/cross-page-reconciliation/v16-supplier-clearance",
    "AS-003": "Finance_Security/procurement/accounts-payable/cross-page-reconciliation/v16-payment-certification",
    "CUAD-ORIGINAL-01": "Finance_Security/commerce/contract-review/identity-and-lifecycle/cuad-sec-v4",
    "CUAD-ORIGINAL-02": "Finance_Security/commerce/contract-review/competition-and-market-rights/cuad-sec-v4",
    "CUAD-ORIGINAL-03": "Finance_Security/commerce/contract-review/termination-and-transfer/cuad-sec-v4",
    "CUAD-ORIGINAL-04": "Finance_Security/commerce/contract-review/commercial-commitments/cuad-sec-v4",
    "CUAD-ORIGINAL-05": "Finance_Security/commerce/contract-review/ip-and-licensing/cuad-sec-v4",
    "CUAD-ORIGINAL-06": "Finance_Security/commerce/contract-review/liability-and-assurance/cuad-sec-v4",
    "D05-F03-T01": "Finance_Security/payment/payments-and-funds/pay-docs/fatura-sec-v12",
    "D05-F03-T02": "Finance_Security/payment/payments-and-funds/pay-initiate/fatura-sec-v12",
    "D05-F03-T03": "Finance_Security/payment/payments-and-funds/transfer-funds/fatura-sec-v12",
    "D05-F03-T04": "Finance_Security/payment/payments-and-funds/refund-reverse/fatura-sec-v12",
    "D05-F03-T05": "Finance_Security/payment/payments-and-funds/reconcile-settle/fatura-sec-v12",
    "D05-F05-R01": "Finance_Security/accounting/debt-waterfall/source-review/v16-debt-waterfall",
    "D05-F05-R02": "Finance_Security/accounting/formula-audit/source-review/v16-formula-audit",
    "D05-F05-R03": "Finance_Security/accounting/cash-flow/source-review/v16-cash-flow",
    "D05-F05-R04": "Finance_Security/accounting/return-windows/source-review/v16-return-windows",
    "D05-F05-R05": "Finance_Security/accounting/fiscal-recon/source-review/v16-fiscal-recon",
    "D05-F05-R06": "Finance_Security/accounting/chart-audit/source-review/v16-chart-audit",
    "D05-F05-R07": "Finance_Security/accounting/forecast-bridge/source-review/v16-forecast-bridge",
}


def main() -> None:
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    updated = 0
    for entry in cat.get("tasks", []):
        tid = entry.get("id")
        if tid not in NEW_PATHS:
            continue
        rel = NEW_PATHS[tid]
        tjson = json.loads((ROOT / "task" / rel / "task.json").read_text(encoding="utf-8"))
        entry.pop("historical_paths", None)
        entry["path"] = f"{rel}/task.json"
        entry["mapping_status"] = "pending_review"
        entry["candidate_l1_ids"] = tjson["l1_ids"]
        entry["candidate_l2_ids"] = tjson["l2_ids"]
        entry["taxonomy_dimensions"] = tjson["taxonomy_dimensions"]
        entry["evidence"] = [
            f"{rel}/tests/rubric.json",
            f"{rel}/tests/grade.py",
            f"{rel}/tests/test.sh",
        ]
        entry["runtime_evidence"] = [
            f"../traj_and_artifacts/Finance_Security/neon-high/{tid}/trial-1/result.json",
        ]
        updated += 1
    CATALOG.write_text(json.dumps(cat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {updated} tasks in {CATALOG}")


if __name__ == "__main__":
    main()
