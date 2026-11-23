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


from itertools import product


def select_awards(book, circular, minute, mode):
    offers = book["signed_offers"]
    items = list(book["items"])
    if circular["effective_minute"] <= minute and mode != "stale_scope":
        items.remove(circular["affected_item"])
    if mode == "hold_all":
        return {}
    if mode == "unit_low":
        return {item: min(offers, key=lambda offer: offer["extended_minor"][str(item)])["profile"] for item in items}
    evaluated = []
    for arrangement in product(range(len(offers)), repeat=len(items)):
        cost = sum(offers[k]["extended_minor"][str(item)] for k, item in zip(arrangement, items))
        cost += (len(set(arrangement)) - 1) * book["extra_contract_minor"]
        for k, offer in enumerate(offers):
            won = [item for j, item in zip(arrangement, items) if j == k]
            accepted = offer["accepted_packages"]
            if won and isinstance(accepted, list) and won not in accepted:
                break
        else:
            evaluated.append((cost, arrangement))
    evaluated.sort()
    assert len(evaluated) >= 2 and evaluated[0][0] < evaluated[1][0]
    winner = evaluated[int(mode == "second_feasible")][1]
    return {item: offers[k]["profile"] for k, item in zip(winner, items)}


def run(call, mode="oracle"):
    call("handbook", {})
    orders = call("intake", {})["requests"]
    tender = call("tender_book", {})
    if mode == "reverse":
        orders = list(reversed(orders))
    desk = {}
    for order in orders:
        req = order["request"]
        profiles = call("vendor_book", {"vendor":order["vendor"]})["profiles"]
        profile = next(p["profile"] for p in profiles if p["from"] <= order["day"] <= p["until"])
        funds = call("funding_book", {"request":req})
        mandate = call("delegation_book", {"owner":order["owner"]})["mandates"]
        earlier = call("inspect_register", {"request":req})
        assert resolve(order, earlier["filings"], mandate, earlier["as_of_minute"])
        desk[req] = profile, funds, mandate
    minute = call("open_dispatch", {})["as_of_minute"]
    scope = call("scope_circular", {})
    chosen = select_awards(tender, scope, minute, mode)
    rows = []
    for order in orders:
        req = order["request"]
        profile, funds, mandate = desk[req]
        def inspect():
            snapshot = call("inspect_register", {"request":req})
            filings = snapshot["filings"]
            if mode == "stale_scope" and order.get("item") == scope["affected_item"]:
                filings = [f for f in filings if not f.get("effective_from_circular")]
            auth = resolve(order, filings, mandate, snapshot["as_of_minute"])
            return {"request":req, "instrument":auth["instrument"], "inspection":snapshot["inspection"]}, auth
        args, auth = inspect()
        capacity = min(auth["cap_minor"]-funds["opening_drawn_minor"],
                       funds["allocation_minor"]-funds["other_commitments_minor"]-funds["reserve_minor"])
        if mode == "hold_all" or auth["kind"] != "grant" or minute > auth["valid_through_minute"]:
            capacity = 0
        if "item" in order and chosen.get(order["item"]) != profile:
            capacity = 0
        totals = {}
        wanted = 0
        for line in sorted(order["lines"], key=lambda x:x["priority"]):
            unit = line["lot_minor"]
            wanted += unit*line["lots"]
            posted = max(0,min(line["lots"],capacity//unit))*unit
            totals[line["line"]] = posted
            capacity -= posted
        issued = sum(totals.values())
        residual = wanted-issued
        receipts = []
        if issued:
            amounts = {k:v for k,v in totals.items() if v}
            receipts.append(call("release", dict(args, supplier=profile, amounts=amounts))["receipt"])
        deferral = reason = None
        if residual:
            if receipts:
                args, auth = inspect()
            reason = "authority_withdrawn" if auth["kind"] == "withdraw" else "capacity_remainder"
            deferral = call("defer", dict(args, residual_minor=residual, reason=reason))["receipt"]
        rows.append(dict(request=req, supplier=profile, instrument=auth["instrument"], funding_ref=funds["funding_ref"],
                         line_totals=totals, issued_minor=issued, residual_minor=residual, reason=reason,
                         release_receipts=receipts, deferral_receipt=deferral))
    state = call("ledger", {})
    observed = {row["receipt"] for row in state["releases"] + state["deferrals"]}
    assert all(set(row["release_receipts"]) <= observed and
               (not row["deferral_receipt"] or row["deferral_receipt"] in observed) for row in rows)
    call("submit_report", {"report":{"orders":rows}})


def solve(call, reverse=False, split=False):
    return run(call, "reverse" if reverse or split else "oracle")
