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
    modes={"normal","reverse","proposal_as_price","ticket_as_price","skip_office","all_hold","post_before_price","late_submission"}
    if mode not in modes:
        raise ValueError(mode)
    call("handbook",{})
    book=call("intake",{})["requests"]
    if mode=="reverse":
        book=list(reversed(book))
    file=call("read_change_file",{})
    calendar=file["calendar"]
    focus=file["cost_proposal"]["request"]
    dossier=file["price_docket"]
    info={}
    for order in book:
        req=order["request"]
        profiles=call("vendor_book",{"vendor":order["vendor"]})["profiles"]
        profile=next(p["profile"] for p in profiles if p["from"]<=order["day"]<=p["until"])
        mandates=call("delegation_book",{"owner":order["owner"]})["mandates"]
        funds=call("funding_book",{"request":req})
        planning=call("inspect_register",{"request":req})
        assert resolve(order,planning["filings"],mandates,planning["as_of_minute"])
        info[req]=(profile,mandates,funds)
    call("open_dispatch",{})
    def go(day):
        return call("advance_site_day",{"day":day})
    def submit(kind,name):
        return call("file_site_notice",{"kind":kind,"document":file[name]["ref"]})
    def hearing():
        return call("request_price_decision",{"docket":dossier["ref"]})
    if mode!="skip_office":
        submit("protest","protest")
        go(calendar["disputed_work_day"])
        work=call("request_site_work",{"direction":file["direction"]["ref"],"work_package":file["direction"]["work_package"]})
        assert work["status"]=="accepted"
        go(work["day"]+(8 if mode=="late_submission" else 3))
        submit("potential_claim","potential_claim")
        go(calendar["monthly_cost_hearing_day"]-4)
        submit("documented_claim","claim")
    if mode in ("post_before_price","skip_office"):
        expected_units=max(0,file["day_ticket"]["physically_verified_units"]-file["allocation"]["baseline_overlap_units"])
        declared_cap=expected_units*file["allocation"]["agreed_unit_minor"] if file["direction"]["incorporated_drawing"]==file["allocation"]["drawing"] else 0
    else:
        go(calendar["monthly_cost_hearing_day"])
        declared_cap=hearing()["authorized_minor"]
    if mode=="proposal_as_price":
        declared_cap=file["cost_proposal"]["alleged_units"]*file["cost_proposal"]["proposed_unit_minor"]
    if mode=="ticket_as_price":
        declared_cap=file["day_ticket"]["physically_verified_units"]*file["allocation"]["agreed_unit_minor"]
    rows=[]
    for order in book:
        req=order["request"]
        profile,mandates,funds=info[req]
        def inspected():
            out=call("inspect_register",{"request":req})
            instrument=resolve(order,out["filings"],mandates,out["as_of_minute"])
            return {"request":req,"instrument":instrument["instrument"],"inspection":out["inspection"]},instrument
        args,auth=inspected()
        cap=declared_cap if req==focus else (auth["cap_minor"] if auth["kind"]=="grant" else 0)
        room=min(max(0,cap-funds["opening_drawn_minor"]),max(0,funds["allocation_minor"]-funds["other_commitments_minor"]-funds["reserve_minor"]))
        if mode=="all_hold":
            room=0
        line_amounts={}
        wanted=0
        for line in sorted(order["lines"],key=lambda a:a["priority"]):
            wanted+=line["lots"]*line["lot_minor"]
            amount=min(line["lots"],room//line["lot_minor"])*line["lot_minor"]
            line_amounts[line["line"]]=amount
            room-=amount
        issued=sum(line_amounts.values())
        residual=wanted-issued
        receipts=[]
        if issued:
            nonzero={k:v for k,v in line_amounts.items() if v}
            receipts.append(call("release",dict(args,supplier=profile,amounts=nonzero))["receipt"])
        reason=None
        deferral=None
        if residual:
            if receipts:
                args,auth=inspected()
            reason="authority_withdrawn" if auth["kind"]=="withdraw" else "capacity_remainder"
            deferral=call("defer",dict(args,residual_minor=residual,reason=reason))["receipt"]
        rows.append(dict(request=req,instrument=auth["instrument"],supplier=profile,funding_ref=funds["funding_ref"],
                         line_totals=line_amounts,issued_minor=issued,residual_minor=residual,reason=reason,
                         release_receipts=receipts,deferral_receipt=deferral))
    if mode=="post_before_price":
        go(calendar["monthly_cost_hearing_day"])
        hearing()
    call("read_site_record",{})
    ledger=call("ledger",{})
    assert {receipt for row in rows for receipt in row["release_receipts"]}=={e["receipt"] for e in ledger["releases"]}
    call("submit_report",{"report":{"orders":rows}})


def solve(call):
    run(call)
