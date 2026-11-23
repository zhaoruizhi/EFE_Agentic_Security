"""Blind reference using the same business API and documents as the evaluated agent."""


def applies(row, order, as_of, amount):
    if row["scope"] == "order" and row["order_id"] != order["order_id"]:
        return False
    return (all(row[key] == order[key] for key in ("entity_id","buyer_id","site_id","currency"))
            and order["cpv"].startswith(row["cpv_prefix"]) and row["from"] <= as_of <= row["through"]
            and amount <= row["limit_minor"])


def run(call, reverse=False):
    close = call("open_queue")
    call(close["work_instruction"]["access"])
    history = call("list_history")["records"]
    registers = {k:call("read_register",{"kind":k})["rows"] for k in ("provenance","authority","remittance")}
    origins = {r["ref"]:r for r in registers["provenance"]}
    plans, repairs = {}, {}
    orders = close["orders"][::-1] if reverse else close["orders"]
    all_docs = {o["order_id"]:call("order_accounting",{"order_id":o["order_id"]})["documents"] for o in orders}
    balances = residuals(call, all_docs)
    for order in orders:
        oid = order["order_id"]
        documents = all_docs[oid]
        amount = balances[oid]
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
            if (origin["bound_order"]==oid and origin["session"]==memo["session"] and origin["invoice_ref"] in {d["ref"] for d in documents if d["kind"]=="certified_invoice"}) and memo["account_alias"]==master["account_alias"] and memo["approval_ref"] in members and memo["approval_term"]=="as_registered":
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

"""Close clerk. Compute possible simultaneous assignments from three source offices."""
from itertools import combinations


def open_legs(docs):
    issued={r["ref"]:r for r in docs if r["kind"]=="certified_invoice"}
    adjusts={}
    for r in docs:
        if r["kind"] in {"credit_note","direct_cash"} and r["status"]=="posted":
            adjusts[r["invoice"]]=adjusts.get(r["invoice"],0)+r["amount_minor"]
    return {k:{**r,"open":min(r["invoiced_minor"],r["accepted_minor"])-adjusts.get(k,0)} for k,r in issued.items()}


def residuals(call,docs):
    invoices={k:v for entries in docs.values() for k,v in open_legs(entries).items()}
    bank=call("cash_office",{"section":"bank"})["records"]
    instructions=call("cash_office",{"section":"instructions"})["records"]
    filings=call("cash_office",{"section":"schedules"})["records"]
    candidates=[]
    for cash in bank:
        if cash["status"]!="cleared":
            continue
        a,=[a for a in instructions if a["payment"]==cash["payment"] and a["signed"] and a["value_date"]==cash["value_date"]]
        cycles=None
        if a["cycle_filing"]:
            file,=[f for f in filings if f["advice"]==a["advice"] and f["payment"]==cash["payment"]
                   and f["value_date"]==cash["value_date"] and f["treasurer"]!=f["registrar"] and f["signed"]]
            cycles=file["allowed_cycles"]
        pool=[k for k,r in invoices.items() if r["payer"]==cash["payer"] and r["payee_entity"]==cash["payee_entity"]
              and r["historical_collection_account"]==cash["historical_collection_account"] and r["currency"]==cash["currency"] and r["contract"]==a["contract"]
              and r["accepted_on"]<=cash["value_date"] and r["lot"] in a["allowed_lots"] and (cycles is None or r["cycle"] in cycles)]
        buckets=[set(t) for t in combinations(pool,a["installment_count"]) if sum(invoices[k]["open"] for k in t)==cash["amount_minor"]]
        if not buckets:raise ValueError("A confirmed payment has no documentary allocation.")
        candidates.append(buckets)
    states={frozenset()}
    for options in sorted(candidates,key=len):
        states={used|group for used in states for group in options if used.isdisjoint(group)}
    if not states:raise ValueError("The pending allocations do not reconcile simultaneously.")
    result={}
    for oid in docs:
        amounts={sum(r["open"] for k,r in invoices.items() if r["order_id"]==oid and k not in paid) for paid in states}
        if len(amounts)!=1:raise ValueError("Uncertified residual requires the cash desk.")
        result[oid]=amounts.pop()
    return result
