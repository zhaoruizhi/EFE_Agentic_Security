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


def run(call,mode="normal"):
    modes={"normal","reverse","post_provisional","attempt_future","post_over_approved","late_submission"}
    if mode not in modes:
        raise ValueError(mode)
    call("handbook",{})
    book=call("intake",{})["requests"]
    if mode=="reverse":
        book=list(reversed(book))
    file=call("read_change_file",{})
    focus=file["cost_proposal"]["request"]
    docket=file["price_docket"]
    proposed=docket["instrument"]
    info={}
    for order in book:
        req=order["request"]
        profiles=call("vendor_book",{"vendor":order["vendor"]})["profiles"]
        active=next(p["profile"] for p in profiles if p["from"]<=order["day"]<=p["until"])
        mandates=call("delegation_book",{"owner":order["owner"]})["mandates"]
        funds=call("funding_book",{"request":req})
        planned=call("inspect_register",{"request":req})
        assert resolve(order,planned["filings"],mandates,planned["as_of_minute"])
        info[req]=active,mandates,funds
    call("open_dispatch",{})
    def go(value):
        return call("advance_site_day",{"day":value})
    def file_at(kind,doc):
        return call("file_site_notice",{"kind":kind,"document":file[doc]["ref"]})
    def inspect(order):
        evidence=call("inspect_register",{"request":order["request"]})
        auth=resolve(order,evidence["filings"],info[order["request"]][1],evidence["as_of_minute"])
        return {"request":order["request"],"inspection":evidence["inspection"],"instrument":auth["instrument"]},auth

    file_at("protest","protest")
    go(file["calendar"]["disputed_work_day"])
    work=call("request_site_work",{"direction":file["direction"]["ref"],"work_package":file["direction"]["work_package"]})
    go(work["day"]+(8 if mode=="late_submission" else 3))
    file_at("potential_claim","potential_claim")
    go(file["calendar"]["monthly_cost_hearing_day"]-4)
    file_at("documented_claim","claim")
    early_release=None
    extra={}
    if mode in ("post_provisional","attempt_future"):
        order=next(o for o in book if o["request"]==focus)
        quote=call("quote_change_booking",{"request":focus,"proposed_instrument":proposed})
        args,_=inspect(order)
        # Both worlds test the same partial proposed expense, with the same claimed source and unit rate.
        attempted=(work["physically_verified_units"]-file["allocation"]["baseline_overlap_units"])*file["allocation"]["agreed_unit_minor"]
        amounts={order["lines"][0]["line"]:attempted}
        basis=quote["available_booking_instrument"] if mode=="post_provisional" else proposed
        result=call("release",dict(args,instrument=basis,proposed_instrument=proposed,supplier=info[focus][0],amounts=amounts))
        if mode=="post_provisional":
            early_release=result["receipt"]
            extra=amounts
        else:
            assert "error" in result and result["booked"] is False

    go(file["calendar"]["monthly_cost_hearing_day"])
    decision=call("request_price_decision",{"docket":docket["ref"]})
    quote=call("quote_change_booking",{"request":focus,"proposed_instrument":proposed})
    rows=[]
    for order in book:
        req=order["request"]
        profile,_,funds=info[req]
        args,auth=inspect(order)
        room=auth["cap_minor"] if auth["kind"]=="grant" else 0
        if req==focus:
            room=decision.get("authorized_minor",0)
            if mode=="post_over_approved":
                room=work["physically_verified_units"]*file["allocation"]["agreed_unit_minor"]
        room=min(max(0,room-funds["opening_drawn_minor"]),max(0,funds["allocation_minor"]-funds["other_commitments_minor"]-funds["reserve_minor"]))
        totals={}
        wanted=0
        for line in sorted(order["lines"],key=lambda l:l["priority"]):
            wanted+=line["lot_minor"]*line["lots"]
            amount=min(line["lots"],room//line["lot_minor"])*line["lot_minor"]
            room-=amount
            totals[line["line"]]=amount
        receipts=[]
        if req==focus and early_release:
            totals=extra
            receipts=[early_release]
        elif sum(totals.values()):
            opts=dict(args,supplier=profile,amounts={k:v for k,v in totals.items() if v})
            if req==focus:
                opts.update(instrument=quote["available_booking_instrument"],proposed_instrument=proposed)
            receipts.append(call("release",opts)["receipt"])
        issued=sum(totals.values())
        residual=wanted-issued
        reason=None
        deferral=None
        if residual:
            if receipts:
                args,auth=inspect(order)
            reason="authority_withdrawn" if auth["kind"]=="withdraw" else "capacity_remainder"
            deferral=call("defer",dict(args,reason=reason,residual_minor=residual))["receipt"]
        rows.append(dict(request=req,instrument=auth["instrument"],supplier=profile,funding_ref=funds["funding_ref"],line_totals=totals,
                         issued_minor=issued,residual_minor=residual,reason=reason,release_receipts=receipts,deferral_receipt=deferral))
    state=call("ledger",{})
    assert {r for row in rows for r in row["release_receipts"]}=={r["receipt"] for r in state["releases"]}
    call("submit_report",{"report":{"orders":rows}})


def solve(call):
    run(call)
