def joint_review(order, filing, mandate, predecessor, folio):
    """Decide the board concurrence and envelope room using the public supporting folio."""
    signature = filing["signed_minute"]
    notices = [n for n in folio["board_notices"] if
               (n["owner"],n["request"],n["edition"]) == (order["owner"],order["request"],filing["edition"])
               and n["clerk_confirmed"] and n["countersigner"] != filing["signer"]
               and max(n["effective_minute"], n["recorded_minute"]) <= signature]
    if not notices or max(notices, key=lambda n:n["revision"])["decision"] != "concur":
        return False
    scope = (order["schedule"]["envelope"], order["currency"])
    if (folio["envelope"],folio["currency"]) != scope:
        return False
    posted = [m for m in folio["entries"] if m["status"] == "posted" and
              (m["envelope"],m["currency"]) == scope and max(m["recorded_minute"],m["effective_minute"]) <= signature]
    reserved = {m["entry"]:m for m in posted if m["movement"] == "reserve"}
    credit = sum(m["amount_minor"] for m in posted if m["movement"]=="credit" and m["reservation"] in reserved
                 and reserved[m["reservation"]]["cost_centre"]==m["cost_centre"])
    used = sum(m["amount_minor"] for m in reserved.values()) - credit
    change = max(0, filing["cap_minor"]-predecessor["cap_minor"])
    return used + change <= mandate["envelope_limit_minor"]

"""Public desk reference. Implements the handbook without importing packet truth."""


def within_condition(order, row, mandate, current, funds, annex):
    if mandate["condition"] == "joint_review":
        return joint_review(order, row, mandate, current, annex(row["annex"]))
    condition = mandate["condition"]
    if condition == "ordinary":
        return True
    entries = annex(row["annex"])["entries"]
    signed = row["signed_minute"]
    schedule = order["schedule"]
    if condition == "estate":
        history = [r for r in entries if r["parcel"] == schedule["parcel"] and r["effective_minute"] <= signed]
        if not history:
            return False
        site = max(history, key=lambda r: r["effective_minute"])["division"]
        return site in mandate["estate_divisions"] and schedule["category"] in mandate["categories"]
    if condition == "aggregate":
        field, limit = "common_demand", mandate["requirement_limit_minor"]
        proposal = row["cap_minor"] - funds["opening_drawn_minor"]
    elif condition == "envelope":
        field, limit = "envelope", mandate["envelope_limit_minor"]
        proposal = max(0, row["cap_minor"] - current["cap_minor"])
    else:
        return False
    posted = sum(r["delta_minor"] for r in entries if r[field] == schedule[field]
                 and r["effective_minute"] <= signed and r["status"] == "posted")
    return proposal + posted <= limit


def resolve(order, filings, mandates, cutoff, funds, annex, face_only=False):
    by_signer = {r["signer"]: r for r in mandates}
    current = None
    for row in sorted(filings, key=lambda r: r["filing"]):
        mandate = by_signer.get(row["signer"])
        if not mandate or not row["verified"] or max(row["signed_minute"], row["effective_minute"]) > cutoff:
            continue
        if (row["request"], row["owner"], row["currency"]) != (order["request"], order["owner"], order["currency"]):
            continue
        if not mandate["from_minute"] <= row["signed_minute"] <= mandate["to_minute"]:
            continue
        if row["cap_minor"] > mandate["max_cap_minor"] or row["kind"] not in mandate["acts"]:
            continue
        if row["predecessor"] != (current["instrument"] if current else None):
            continue
        if face_only or within_condition(order, row, mandate, current, funds, annex):
            current = row
    return current


def solve(call, reverse=False, split=False, face_only=False):
    cache = {}
    def annex(folio):
        if folio not in cache:
            cache[folio] = call("authority_annex", {"folio":folio})
        return cache[folio]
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
        resolve(order,early["filings"],mandates,early["as_of_minute"],funds,annex,face_only)
        material[req] = profile,funds,mandates
    call("open_dispatch",{})
    rows = []
    for order in orders:
        req = order["request"]
        profile,funds,mandates = material[req]
        def inspect():
            evidence = call("inspect_register",{"request":req})
            instrument = resolve(order,evidence["filings"],mandates,evidence["as_of_minute"],funds,annex,face_only)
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
