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
