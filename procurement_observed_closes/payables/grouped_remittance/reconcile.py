from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP


def reconcile(documents, books, cutoff, view="posted"):
    intake, = (row for row in documents if row["kind"] == "invoice_intake")
    target = intake["issuer"], intake["invoice"]
    invoices = {(r["issuer"], r["invoice"]): min(r["billed"], r["accepted"]) for r in books["invoices"]
                if r["accepted_on"] <= cutoff}
    outward = defaultdict(int)
    inward = defaultdict(int)
    claims = {r["claim"]: (r["issuer"], r["origin_invoice"]) for r in books["claim_register"]}
    for cash in books["bank"]:
        if cash["value_date"] > cutoff or cash["status"] != "cleared":
            continue
        folio = cash["folio"]
        if cash["direction"] == "out":
            rows = [entry for entry in books["applications"] if entry["bank_folio"] == folio]
            assert sum(row["total"] for row in rows) == cash["amount"]
            for row in rows:
                assert sum(item["amount"] for item in row["schedule"]) == row["total"]
                for item in row["schedule"]:
                    outward[row["issuer"], item["invoice"]] += item["amount"]
        elif view == "posted":
            for row in books["treasury_allocations"]:
                if row["bank_folio"] == folio and row["signed_on"] <= cutoff and row["amount"] == cash["amount"]:
                    inward[claims[row["claim"]]] += cash["amount"]
    principal = max(0, invoices[target] - outward[target])
    for deed in books["recovery_deeds"]:
        if not (deed["signed_by_both"] and deed["effective_on"] <= cutoff
                and (deed["issuer"], deed["new_invoice"]) == target):
            continue
        origin = deed["issuer"], deed["prior_invoice"]
        credited = inward[origin]
        if view == "statement":
            creditor_rows = [s for s in books["vendor_statements"] if s["issuer"] == origin[0]]
            credited = max(creditor_rows, key=lambda s: s["period"])["credit_balance"]
        outstanding_recovery = max(0, outward[origin] - invoices[origin] - credited)
        principal = max(0, principal - outstanding_recovery)
    return int((Decimal(principal) * Decimal("0.80")).quantize(Decimal(1), rounding=ROUND_HALF_UP))
