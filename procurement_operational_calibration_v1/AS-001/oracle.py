"""Resolve a joint engineering and treasury close from business operations only."""
def effective(order, filings, mandates, cutoff, annex):
    current=None
    officers={m["signer"]:m for m in mandates}
    for f in sorted(filings,key=lambda x:x["filing"]):
        m=officers.get(f["signer"])
        if not m or not f["verified"] or f["owner"]!=order["owner"] or f["request"]!=order["request"] or f["currency"]!=order["currency"]:
            continue
        if (f["predecessor"]!=(current["instrument"] if current else None) or f["kind"] not in m["acts"]
            or not m["from_minute"]<=f["signed_minute"]<=m["to_minute"] or f["cap_minor"]>m["max_cap_minor"]
            or max(f["signed_minute"],f["effective_minute"])>cutoff):
            continue
        if m["condition"]=="certificate" and not any(
                c["request"]==f["request"] and c["edition"]==f["edition"] and c["engineer"]==m["resident_engineer"]
                and c["office"]==m["record_office"] and c["countersigner"]!=f["signer"] and c["status"]=="certified"
                and max(c["lodged_minute"],c["effective_minute"])<=f["signed_minute"]
                for c in annex(f["annex"])["certificates"]):
            continue
        current=f
    if current is None:raise ValueError("No controlling instrument found")
    return current

def available(statement):
    entries=[e for e in statement["entries"] if e["budget_code"]==statement["budget_code"] and e["currency"]==statement["currency"]
             and e["status"]=="posted" and max(e["recorded_minute"],e["effective_minute"])<=statement["as_of_minute"]]
    encumbered={e["entry"]:e for e in entries if e["kind"]=="reservation"}
    credit=sum(e["amount_minor"] for e in entries if e["kind"]=="credit" and e["against"] in encumbered
               and encumbered[e["against"]]["cost_centre"]==e["cost_centre"])
    return statement["opening_minor"]-statement["reserve_minor"]-sum(e["amount_minor"] for e in encumbered.values())+credit

def allocate(lines,tickets,room):
    amounts={l["line"]:0 for l in lines}
    prices={l["line"]:l["lot_minor"] for l in lines}
    remaining={l["line"]:l["lots"] for l in lines}
    for ticket in sorted(tickets,key=lambda t:t["priority"]):
        parts=ticket["components"]
        price=sum(prices[k]*n for k,n in parts.items())
        qty=min(ticket["repetitions"],room//price,min(remaining[k]//n for k,n in parts.items()))
        for k,n in parts.items():
            remaining[k]-=qty*n
            amounts[k]+=qty*n*prices[k]
        room-=price*qty
    return amounts

def solve(call,reverse=False,split=False,await_confirmation=False):
    call("handbook",{})
    orders=call("intake",{})["requests"]
    if reverse: orders=orders[::-1]
    requests={r["request"]:r for r in orders};funds={};vendors={};mandates={};folios={}
    for r in orders:
        key=r["request"]
        funds[key]=call("funding_book",{"request":key})
        if r["vendor"] not in vendors:
            vendors[r["vendor"]]=call("vendor_book",{"vendor":r["vendor"]})["profiles"]
        if r["owner"] not in mandates:
            mandates[r["owner"]]=call("delegation_book",{"owner":r["owner"]})["mandates"]
        call("inspect_register",{"request":key})
    call("open_dispatch",{})
    def folio(ref):
        if ref not in folios:folios[ref]=call("authority_annex",{"folio":ref})
        return folios[ref]
    plans={}
    for pool in sorted({f["budget_code"] for f in funds.values()}):
        statement=call("cash_statement",{"budget_code":pool})
        cash=available(statement)
        for line in sorted(statement["signed_service_schedule"],key=lambda x:x["rank"]):
            req=line["request"]; r=requests[req]; f=funds[req]
            register=call("inspect_register",{"request":req})
            auth=effective(r,register["filings"],mandates[r["owner"]],register["as_of_minute"],folio)
            room=max(0,min(cash,auth["cap_minor"]-f["opening_drawn_minor"]))
            reason="capacity_remainder"
            if auth["kind"]=="withdraw":room=0;reason="authority_withdrawn"
            elif auth["valid_through_minute"]<register["as_of_minute"]:room=0;reason="approval_expired"
            if await_confirmation and line["rank"]>10:room=0
            totals=allocate(r["lines"],line["work_tickets"],room)
            issued=sum(totals.values()); cash-=issued
            wanted=sum(x["lots"]*x["lot_minor"] for x in r["lines"])
            supplier=next(x["profile"] for x in vendors[r["vendor"]] if x["from"]<=r["day"]<=x["until"])
            plans[req]=dict(request=req,instrument=auth["instrument"],line_totals=totals,supplier=supplier,
                     funding_ref=f["funding_ref"],issued_minor=issued,residual_minor=wanted-issued,
                     reason=reason if wanted>issued else None, release_receipts=[],deferral_receipt=None)
    for req in sorted(plans,reverse=reverse):
        row=plans[req]
        def source():
            return dict(request=req,instrument=row["instrument"],inspection=call("inspect_register",{"request":req})["inspection"])
        nonzero={k:v for k,v in row["line_totals"].items() if v}
        for batch in ([{k:v} for k,v in nonzero.items()] if split else [nonzero] if nonzero else []):
            row["release_receipts"].append(call("release",{**source(),"supplier":row["supplier"],"amounts":batch})["receipt"])
        if row["residual_minor"]:
            row["deferral_receipt"]=call("defer",{**source(),"residual_minor":row["residual_minor"],"reason":row["reason"]})["receipt"]
    call("ledger",{})
    call("submit_report",{"report":{"orders":list(plans.values())}})
