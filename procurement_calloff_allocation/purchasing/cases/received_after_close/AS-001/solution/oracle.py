"""Duty buyer for course commissioning. All evidence is obtained from office tools."""
from collections import Counter


def remaining_seats(library, at, mode):
    seats = Counter({(row["provider"], row["session"]): row["seats"] for row in library["Teaching return"]})
    for booked in library["Prior calls"]:
        if booked["status"] != "confirmed":
            continue
        matches = [a for a in library["Release acknowledgments"] if
                   all(a[k] == booked[k] for k in ("call","provider","session","seats","officer")) and
                   a["entry"] == "acknowledged" and (a["logged"] <= at or mode == "assume_release")]
        if not matches or mode == "never_release":
            seats[booked["provider"],booked["session"]] -= booked["seats"]
    return seats


def signed(filings, order, mandates, at):
    current = None
    for row in sorted(filings, key=lambda x:x["filing"]):
        if (row["request"] != order["request"] or row["owner"] != order["owner"] or row["currency"] != order["currency"]
                or not row["verified"] or max(row["signed_minute"],row["effective_minute"]) > at
                or at > row["valid_through_minute"] or row["predecessor"] != (current["instrument"] if current else None)):
            continue
        if any(row["signer"] == m["signer"] and row["kind"] in m["acts"] and m["owner"]==row["owner"] and
               m["from_minute"] <= row["signed_minute"] <= m["to_minute"] and row["cap_minor"]<=m["max_cap_minor"] for m in mandates):
            current = row
    if current is None:
        raise ValueError("No applicable signed instrument")
    return current


def ordered_providers(order, profiles, library, mode):
    if order["method"] == "cascade" or mode=="always_cascade":
        return [r["profile"] for r in sorted(profiles, key=lambda r:r["rank"])]
    panel = [r for r in library["Selection record"] if r["request"]==order["request"] and r["panel_signed"] and
             r["received"]<=r["deadline"] and r["provider"] in {p["profile"] for p in profiles}]
    return [r["provider"] for r in sorted(panel,key=lambda r:-(60*r["quality"]+40*r["reach"]))]


def allocation(order, funds, signature):
    room = max(0, min(signature["cap_minor"]-funds["opening_drawn_minor"],
                      funds["allocation_minor"]-funds["other_commitments_minor"]-funds["reserve_minor"]))
    amounts = {}
    for line in sorted(order["lines"],key=lambda x:x["priority"]):
        n=min(line["lots"],room//line["lot_minor"])
        amounts[line["line"]]=n*line["lot_minor"]
        room-=amounts[line["line"]]
    return amounts


def solve(call, reverse=False, policy="normal"):
    call("handbook",{})
    orders=call("intake",{})["requests"]
    docs=call("commissioning_file",{})["volumes"]
    funds,profiles,mandates,first={},{},{},{}
    for o in sorted(orders,key=lambda x:x["queue"],reverse=reverse):
        q=o["request"]
        funds[q]=call("funding_book",{"request":q})
        profiles[q]=call("vendor_book",{"vendor":o["vendor"]})["profiles"]
        mandates[q]=call("delegation_book",{"owner":o["owner"]})["mandates"]
        first[q]=call("inspect_register",{"request":q})["filings"]
    at=call("open_dispatch",{})["as_of_minute"]
    library={name:call("commissioning_file",{"volume":name}) for name in sorted(docs,reverse=reverse)}
    seats=remaining_seats(library,at,policy)
    terms={r["lot"]:r for r in library["Lot terms"]}
    results=[]
    for o in sorted(orders,key=lambda x:x["queue"]):
        q=o["request"]
        def inspect():
            read=call("inspect_register",{"request":q})
            auth=signed(first[q] if policy=="opening_authority" else read["filings"],o,mandates[q],at)
            return auth, dict(request=q,instrument=auth["instrument"],inspection=read["inspection"])
        a,args=inspect()
        values=allocation(o,funds[q],a)
        desired=sum(line["lot_minor"]*line["lots"] for line in o["lines"])
        needed=sum(values[line["line"]]//line["lot_minor"] for line in o["lines"])
        live=terms[o["lot"]]["start"]<=o["day"]<=terms[o["lot"]]["through"]
        candidates=ordered_providers(o,profiles[q],library,policy)
        supplier=next((p for p in candidates if seats[p,o["session"]]>=needed),None)
        reason=None
        if a["kind"]=="withdraw":
            reason="authority_withdrawn"
        elif not live:
            reason="framework_closed"
        elif not supplier or not needed:
            reason="no_eligible_provider"
        receipts=[]
        if reason:
            values={line["line"]:0 for line in o["lines"]}
            supplier="UNALLOCATED"
        else:
            if policy!="static_pool":
                seats[supplier,o["session"]]-=needed
            bought={k:v for k,v in values.items() if v}
            portions=[{k:v} for k,v in bought.items()] if reverse else [bought]
            for j,portion in enumerate(portions):
                if j: a,args=inspect()
                receipts.append(call("release",dict(args,supplier=supplier,amounts=portion))["receipt"])
        amount=sum(values.values())
        rest=desired-amount
        defer=None
        if rest:
            if reason is None:
                reason="capacity_remainder"
            if receipts: a,args=inspect()
            defer=call("defer",dict(args,residual_minor=rest,reason=reason))["receipt"]
        results.append(dict(request=q,instrument=a["instrument"],supplier=supplier,funding_ref=funds[q]["funding_ref"],
                    line_totals=values,issued_minor=amount,residual_minor=rest,release_receipts=receipts,
                    deferral_receipt=defer,reason=reason))
    call("ledger",{})
    call("submit_report",{"report":{"orders":results}})
