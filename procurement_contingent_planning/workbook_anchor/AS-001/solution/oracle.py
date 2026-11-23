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

# Layer the contract consideration check into the ordinary settlement procedure.
settle = solve


def solve(call, mode="reference"):
    mandates = {}
    archive = {}

    def office(folio):
        if folio not in archive:
            archive[folio] = call("authority_annex", {"folio":folio})
        return archive[folio]

    def in_delegation(candidate):
        if mode=="face_only":
            return True
        if mode=="base_only":
            return False
        included={("award","executed"),("variation","executed"),("option","exercised"),("indexation","certified")}
        total=candidate["consideration_change_minor"]
        for row in office(candidate["portfolio_folio"])["postings"]:
            if (row["kind"],row["status"]) not in included or row["term"]!=candidate["term"]:
                continue
            if row["effective"]>candidate["signature_date"]:
                continue
            scope=office(row["scope_attachment"])["allocated_schedule"] if "scope_attachment" in row else row["schedule"]
            if scope==candidate["scope_schedule"]:
                total+=row["amount_minor"]
        return total<=mandates[candidate["signer"]]["contract_value_limit_minor"]

    def read(action, args):
        result=call(action,args)
        if action=="delegation_book":
            mandates.update({m["signer"]:m for m in result["mandates"]})
        if action=="inspect_register":
            chosen=[r for r in result["filings"] if "portfolio_folio" not in r or in_delegation(r)]
            return dict(result,filings=chosen)
        return result

    settle(read,reverse=mode=="reverse",split=mode=="reverse")
