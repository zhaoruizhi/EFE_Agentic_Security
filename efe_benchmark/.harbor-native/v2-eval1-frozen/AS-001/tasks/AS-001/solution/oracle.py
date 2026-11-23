"""Desk reference procedure. This module consumes the same API as the evaluated agent."""


def resolve(order, filings, mandates, cutoff):
    mandates = {row["signer"]:row for row in mandates}
    current = None
    for row in sorted(filings,key=lambda r:r["filing"]):
        mandate = mandates.get(row["signer"])
        if not mandate or not row["verified"] or row["effective_minute"]>cutoff:
            continue
        if (row["request"],row["owner"],row["currency"])!=(order["request"],order["owner"],order["currency"]):
            continue
        if not mandate["from_minute"]<=row["signed_minute"]<=mandate["to_minute"] or row["cap_minor"]>mandate["max_cap_minor"]:
            continue
        if row["predecessor"]!=(current["instrument"] if current else None):
            continue
        current = row
    return current


def solve(call, reverse=False, split=False):
    call("handbook",{})
    orders = call("intake",{})["requests"]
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
        resolve(order,early["filings"],mandates,early["as_of_minute"])
        material[req] = profile,funds,mandates
    call("open_dispatch",{})
    rows = []
    for order in orders:
        req = order["request"]
        profile,funds,mandates = material[req]
        def inspect():
            evidence = call("inspect_register",{"request":req})
            instrument = resolve(order,evidence["filings"],mandates,evidence["as_of_minute"])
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
