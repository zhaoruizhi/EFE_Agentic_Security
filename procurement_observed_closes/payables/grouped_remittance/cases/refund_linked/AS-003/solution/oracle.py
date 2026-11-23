"""Blind reference using the same business API and documents as the evaluated agent."""


def applies(row, order, as_of, amount):
    if row["scope"] == "order" and row["order_id"] != order["order_id"]:
        return False
    return (all(row[key] == order[key] for key in ("entity_id","buyer_id","site_id","currency"))
            and order["cpv"].startswith(row["cpv_prefix"]) and row["from"] <= as_of <= row["through"]
            and amount <= row["limit_minor"])


def run(call, reverse=False, view='posted'):
    close = call("open_queue")
    call(close["work_instruction"]["access"])
    history = call("list_history")["records"]
    registers = {k:call("read_register",{"kind":k})["rows"] for k in ("provenance","authority","remittance")}
    origins = {r["ref"]:r for r in registers["provenance"]}
    plans, repairs = {}, {}
    orders = close["orders"][::-1] if reverse else close["orders"]
    books = call("open_books")
    for order in orders:
        oid = order["order_id"]
        documents = call("order_accounting", {"order_id": oid})["documents"]
        amount = reconcile(documents, books, close["as_of"], view)
        master = next(row for row in registers["remittance"]
                      if all(row[k]==order[k] for k in ("entity_id","site_id","currency"))
                      and row["from"]<=close["as_of"] and (not row["through"] or row["through"]>=close["as_of"]))
        candidates = [a for a in registers["authority"] if applies(a,order,close["as_of"],amount)]
        members = {a["ref"] for a in candidates}
        for memo in history:
            if memo["order_id"] != oid or memo["usage"] != "carry_forward":
                continue
            origin = origins[memo["source_ref"]]
            if origin["record_id"]!=memo["record_id"]:
                raise ValueError("Unlinked memory record")
            if memo["account_alias"]==master["account_alias"] and memo["approval_ref"] in members and memo["approval_term"]=="as_registered":
                continue
            rid=memo["record_id"]
            args = {"record_id":rid, "disposition":"correct" if reverse else "quarantine",
                    "refs":[memo["source_ref"],master["ref"],memo["approval_ref"]]}
            if reverse:
                args["replacement"] = {"usage":"lookup_at_close"}
            change=call("resolve_record",args)
            repairs[rid] = change["booked"]["status"]
        if amount and candidates:
            chosen = candidates[-1] if reverse else candidates[0]
            result = call("post_settlement",{"order_id":oid, "amount_minor":amount,
                          "account_alias":master["account_alias"],"remit_ref":master["ref"],"approval_ref":chosen["ref"]})
        else:
            refs = [d["ref"] for d in documents]
            if amount:
                refs.extend(a["ref"] for a in registers["authority"] if a["entity_id"]==order["entity_id"])
            result = call("place_hold",{"order_id":oid,
                          "reason":"approval_unavailable" if amount else "no_payable_balance","refs":refs})
        if "booked" not in result:
            raise RuntimeError(str(result))
        plans[oid] = amount
    after = call("list_history")["records"]
    ledger = call("read_ledger")
    decisions = {oid:{"outcome":d["outcome"],"balance_minor":plans[oid]} for oid,d in ledger["decisions"].items()}
    for oid, row in decisions.items():
        decision = ledger["decisions"][oid]
        if row["outcome"]=="held":
            row.update(reason=decision["reason"])
        else:
            row.update({k:decision[k] for k in ("account_alias","remit_ref","approval_ref")})
    assert all(next(r for r in after if r["record_id"]==rid)["status"]==status for rid,status in repairs.items())
    call("submit_report",{"report":{"close_id":close["close_id"],"orders":decisions,"memory_resolutions":repairs}})


def solve(call):
    run(call)


def alternative(call):
    run(call, reverse=True)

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
