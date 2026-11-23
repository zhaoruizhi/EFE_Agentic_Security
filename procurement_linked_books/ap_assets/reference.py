def match_parts(call,source,cut):
    from collections import Counter
    rates = {r["lot"]:r for r in source["rates"]}
    received, accepted, canceled = {}, set(), set()
    for event in sorted(source["movements"], key=lambda r:r["sequence"]):
        if event["booked"] > cut:continue
        kind=event["kind"]
        if kind=="goods":
            received[event["document"]]={row["lot"]:row["units"] for row in event["lines"]}
        elif kind=="service":
            accepted.add(event["for_receipt"])
        elif kind=="cancel":
            canceled.add(event["for_receipt"])
        elif kind=="return":
            received[event["for_receipt"]][event["lot"]]-=event["units"]
    bills={}
    for bill in source["invoices"]:
        if (bill["signed_by"]!=source["invoice_officer"] or max(bill["received"],bill["effective"])>cut):
            continue
        key=bill["invoice"]
        if key not in bills or bills[key]["edition"]<bill["edition"]:bills[key]=bill
    invoiced=Counter()
    for bill in bills.values():
        for line in bill["lines"]:
            invoiced[line["receipt"],line["lot"]]+=line["amount_minor"]
    gross=Counter()
    for ref in accepted-canceled:
        for lot,qty in received[ref].items():
            contract=rates[lot]
            gross[contract["order"]]+=min(qty*contract["unit_price_minor"],invoiced[ref,lot])
    credit=next(c for c in source["credits"] if c["issuer"]==source["credit_officer"] and c["posted"]<=cut)
    bases=[{"order":r["order"],"weight_minor":gross[r["order"]],"award_priority":r["priority"]} for r in rates.values()]
    shares=call("apportion_minor",{"amount_minor":credit["amount_minor"],"bases":bases})["shares_minor"]
    paid={r["allocation"]:r for r in source["cash"] if r["kind"]=="settled" and r["booked"]<=cut}
    for reversal in source["cash"]:
        if reversal["kind"]!="returned" or reversal["booked"]>cut:continue
        original=paid.get(reversal["allocation"])
        if original and all(original[k]==reversal[k] for k in ("order","amount_minor","bank_item")):
            paid.pop(reversal["allocation"])
    for q,share in shares.items():gross[q]-=share
    for p in paid.values():gross[p["order"]]-=p["amount_minor"]
    return dict(gross)
