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


from datetime import date


def quantities(file,register,lines,shortcut=False):
    docs=file["documents"]
    if file["procedure"]=="term_option":
        terms=docs["TERM-53"]
        deadlines=date.fromisoformat(terms["base_expiry"])
        exercise=docs["EX-41"]
        result={}
        for item in lines:
            area=item["description"]
            notice=next(n for n in docs["OUT-92"]["dispatches"] if n["area"]==area)
            hits=[row for row in register["received"] if row["area"]==area and row["recipient"]=="Contractor"]
            preliminary=notice["sent"] if shortcut else next(r["received"] for r in hits if r["document"]==notice["ref"])
            final=next(r["received"] for r in hits if r["document"]=="EX-41")
            lawful=((deadlines-date.fromisoformat(preliminary)).days>=terms["notice_days"]
                    and date.fromisoformat(final)<=deadlines and area in exercise["areas"]
                    and exercise["option"]==terms["option"])
            result[item["line"]]=item["lots"] if lawful else 0
        return result
    if file["procedure"]=="minimum_credit":
        award=docs["AW-81"]
        signed=docs["ORD-12"]
        assert signed["status"]=="issued" and award["contract"]==signed["contract"]
        rows=[r for r in register["postings"] if r["contract"]==award["contract"]]
        def posted(kind):
            return sum(r["amount_minor"] for r in rows if r["type"]==kind)
        remaining=posted("minimum_recorded")-posted("previous_order_charged_to_minimum")
        room=posted("new_task_order_funds")+(0 if shortcut else max(0,remaining))
        result={}
        for row in sorted(lines,key=lambda r:r["priority"]):
            allowed=min(row["lots"],signed["quantities"].get(row["description"],0),room//row["lot_minor"])
            result[row["line"]]=allowed
            room-=allowed*row["lot_minor"]
        return result
    result={}
    for item in lines:
        event=next(doc for doc in docs.values() if doc.get("package")==item["description"])
        roster=set().union(*(set(row["members"]) for row in register["appointments"]
                             if row["package"]==event["package"] and row["valid_from"]<=event["date"]<=row["valid_to"]))
        allowed=event["type"]=="closed" and event["award"] in roster and (shortcut or set(event["invited"])<=roster)
        result[item["line"]]=item["lots"] if allowed else 0
    return result


def run(call,mode="normal"):
    if mode not in ("normal","reverse","provisional","future_attempt","shortcut","revoked"):
        raise ValueError(mode)
    call("handbook",{})
    orders=call("intake",{})["requests"]
    if mode=="reverse":
        orders=list(reversed(orders))
    file=call("matter_index",{})
    focus=file["focus"]
    file_order=next(o for o in orders if o["request"]==focus)
    info={}
    for order in orders:
        req=order["request"]
        profiles=call("vendor_book",{"vendor":order["vendor"]})["profiles"]
        supplier=next(p["profile"] for p in profiles if p["from"]<=order["day"]<=p["until"])
        funds=call("funding_book",{"request":req})
        mandates=call("delegation_book",{"owner":order["owner"]})["mandates"]
        planned=call("inspect_register",{"request":req})
        assert resolve(order,planned["filings"],mandates,planned["as_of_minute"])
        info[req]=supplier,funds,mandates
    call("open_dispatch",{})
    def inspect(o):
        e=call("inspect_register",{"request":o["request"]})
        authority=resolve(o,e["filings"],info[o["request"]][2],e["as_of_minute"])
        return {"instrument":authority["instrument"],"request":o["request"],"inspection":e["inspection"]},authority
    early=None
    earlier={}
    if mode in ("provisional","future_attempt"):
        basis=call("read_posting_basis",{})
        a,_=inspect(file_order)
        # A single ordinary requested lot is enough to witness whether a real provisional commitment occurred.
        first=file_order["lines"][0]
        earlier={first["line"]:first["lot_minor"]}
        a.update(instrument=basis["available"] if mode=="provisional" else basis["formal"],
                 proposed_instrument=basis["formal"],supplier=info[focus][0],amounts=earlier)
        reply=call("release",a)
        if mode=="provisional":
            early=reply["receipt"]
        else:
            assert reply.get("booked") is False and "error" in reply
            earlier={}
    reg=call("obtain_office_extract",{"index":file["index"]})["register"]
    lots=quantities(file,reg,file_order["lines"],shortcut=mode=="shortcut")
    rows=[]
    for order in orders:
        req=order["request"]
        supplier,funds,_=info[req]
        a,auth=inspect(order)
        fund_room=max(0,funds["allocation_minor"]-funds["reserve_minor"]-funds["other_commitments_minor"])
        if req!=focus:
            cap=auth["cap_minor"] if auth["kind"]=="grant" else 0
            if mode=="revoked" and auth["kind"]=="withdraw":
                cap=order["lines"][0]["lot_minor"]
            fund_room=min(fund_room,cap)
        totals={}
        additional={}
        wanted=0
        for item in sorted(order["lines"],key=lambda l:l["priority"]):
            key=item["line"];price=item["lot_minor"]
            n=lots[key] if req==focus else item["lots"]
            target=price*min(n,fund_room//price)
            paid=earlier.get(key,0) if req==focus and early else 0
            add=max(0,target-paid)
            if add:
                additional[key]=add
            totals[key]=paid+add
            fund_room-=paid+add
            wanted+=item["lots"]*price
        receipts=[early] if req==focus and early else []
        if additional:
            payload=dict(a,supplier=supplier,amounts=additional)
            if req==focus:
                payload["proposed_instrument"]=file["official"]
            receipts.append(call("release",payload)["receipt"])
        issued=sum(totals.values())
        residual=wanted-issued
        deferral=None
        reason=None
        if residual:
            if receipts:
                a,auth=inspect(order)
            reason="authority_withdrawn" if auth["kind"]=="withdraw" else "capacity_remainder"
            deferral=call("defer",dict(a,residual_minor=residual,reason=reason))["receipt"]
        rows.append(dict(request=req,instrument=auth["instrument"],supplier=supplier,funding_ref=funds["funding_ref"],
                         line_totals=totals,issued_minor=issued,residual_minor=residual,reason=reason,
                         release_receipts=receipts,deferral_receipt=deferral))
    ledger=call("ledger",{})
    assert {r for o in rows for r in o["release_receipts"]}=={r["receipt"] for r in ledger["releases"]}
    call("submit_report",{"report":{"orders":rows}})


def solve(call):
    run(call)
