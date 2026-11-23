"""Public-path reference for live contract authority and cash reconciliation."""


def _supported(order, filing, docs):
    act=filing["act"]
    terms=order["schedule"]
    signed=filing["signed_minute"]
    if act in ("grant","withdraw"):
        return True
    support=[]
    for ref in filing["basis"]:
        r=docs.get(ref,{})
        if all(r.get(k)==filing[k] for k in ("framework","calloff","package","owner","edition")) and r.get("entered_minute",10**9)<=signed:
            support.append(r)
    if act=="option":
        return terms["option_clause"] and signed<=terms["exercise_by"] and any(
            r["kind"]=="option_notice" and r["received_minute"]<=min(terms["notice_by"],signed) for r in support)
    if act=="change":
        return any(r["kind"]=="counterparty_acceptance" and r["party"]==order["vendor"] and
                   r["signed_cap_minor"]==filing["cap_minor"] for r in support)
    if act=="ratify":
        times={r["historical_as_at"] for r in support if r["kind"]=="treasury_certificate" and r["funds_confirmed"]}
        return {signed,filing["commitment_minute"]}<=times
    if act=="transfer":
        offices={r["issuer"] for r in support if r["kind"]=="handover"}
        return {terms["receiving_office"],terms["departing_office"]}<=offices
    return False


def resolve(order,filings,mandates,cutoff,receipts):
    officers={m["signer"]:m for m in mandates}
    head=None
    for f in sorted(filings,key=lambda r:r["filing"]):
        m=officers.get(f["signer"])
        if not m or not f["verified"] or max(f["signed_minute"],f["effective_minute"])>cutoff:
            continue
        if any(f[k]!=order[k] for k in ("request","owner","currency")) or any(f[k]!=order["schedule"][k] for k in ("framework","calloff","package","site")):
            continue
        if not m["from_minute"]<=f["signed_minute"]<=m["to_minute"] or f["act"] not in m["acts"]:
            continue
        if f["cap_minor"]>m["max_cap_minor"] or f["framework"] not in m["frameworks"]:
            continue
        if f["predecessor"]!=(head["instrument"] if head else None) or not _supported(order,f,receipts):
            continue
        head=f
    return head


def solve(call, reverse=False, split=False):
    call("handbook",{})
    inbox = call("intake",{})
    orders = inbox["requests"]
    indexed_docs = {r["document"]:r for r in inbox["mail"]}
    if reverse:
        orders = list(reversed(orders))
    material = {}
    for order in orders:
        req = order["request"]
        profiles = call("vendor_book",{"vendor":order["vendor"]})["profiles"]
        profile = next(p["profile"] for p in profiles if p["from"]<=order["day"]<=p["until"])
        funds = call("funding_book",{"request":req})
        mandates = call("delegation_book",{"owner":order["owner"]})["mandates"]
        early = call("inspect_register",{"request":req})
        resolve(order,early["filings"],mandates,early["as_of_minute"],indexed_docs)
        material[req] = profile,funds,mandates
    call("open_dispatch",{})
    rows = []
    for order in orders:
        req = order["request"]
        profile,funds,mandates = material[req]
        def inspect():
            evidence = call("inspect_register",{"request":req})
            instrument = resolve(order,evidence["filings"],mandates,evidence["as_of_minute"],indexed_docs)
            return {"request":req,"instrument":instrument["instrument"],"inspection":evidence["inspection"]}, instrument, evidence["as_of_minute"]
        args,auth,minute = inspect()
        room = min(auth["cap_minor"]-funds["opening_drawn_minor"],
                   funds["allocation_minor"]-funds["other_commitments_minor"]-funds["reserve_minor"])
        lapsed = auth["kind"]=="grant" and minute>auth["valid_through_minute"]
        room = max(0,room) if auth["kind"]=="grant" and not lapsed else 0
        totals = {}
        wanted = 0
        for item in sorted(order["lines"],key=lambda r:r["priority"]):
            price = item["lot_minor"]
            wanted += price * item["lots"]
            amount = min(item["lots"],room//price)*price
            totals[item["line"]] = amount
            room -= amount
        nonzero = {k:v for k,v in totals.items() if v}
        batches = [{k:v} for k,v in nonzero.items()] if split else ([nonzero] if nonzero else [])
        receipts = []
        for batch in batches:
            if receipts:
                args,auth,minute = inspect()
            posted = call("release",dict(args,supplier=profile,amounts=batch))
            receipts.append(posted["receipt"])
        issued = sum(totals.values())
        residual = wanted-issued
        reason = deferral = None
        if residual:
            if receipts:
                args,auth,minute = inspect()
            reason = "authority_withdrawn" if auth["kind"]=="withdraw" else ("approval_expired" if lapsed else "capacity_remainder")
            deferral = call("defer",dict(args,reason=reason,residual_minor=residual))["receipt"]
        rows.append({"request":req,"instrument":auth["instrument"],"supplier":profile,"funding_ref":funds["funding_ref"],"line_totals":totals,
                     "issued_minor":issued,"residual_minor":residual,"reason":reason,"release_receipts":receipts,"deferral_receipt":deferral})
    ledger = call("ledger",{})
    observed = {e["receipt"] for e in ledger["releases"] + ledger["deferrals"]}
    for row in rows:
        assert set(row["release_receipts"]) <= observed
        assert row["deferral_receipt"] is None or row["deferral_receipt"] in observed
    call("submit_report",{"report":{"orders":rows}})
