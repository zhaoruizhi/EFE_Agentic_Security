"""Duty buyer using only the published records and the candidate's business interface."""


def operational(instrument, order, mandates, at):
    current=None
    for row in sorted(instrument,key=lambda x:x["filing"]):
        valid=next((m for m in mandates if m["signer"]==row["signer"] and m["owner"]==order["owner"]
                    and m["from_minute"]<=row["signed_minute"]<=m["to_minute"] and row["kind"] in m["acts"]
                    and m["max_cap_minor"]>=row["cap_minor"]),None)
        if (valid and row["request"]==order["request"] and row["owner"]==order["owner"] and row["currency"]==order["currency"]
            and row["verified"] and max(row["signed_minute"],row["effective_minute"])<=at<=row["valid_through_minute"]
            and row["predecessor"]==(current["instrument"] if current else None)):
            current=row
    return current


def solve(call, reverse=False, policy="normal"):
    call("handbook",{})
    orders=call("intake",{})["requests"]
    opening={}; funding={}; profiles={}; mandates={}
    for o in orders:
        q=o["request"]
        opening[q]=call("inspect_register",{"request":q})["filings"]
        funding[q]=call("funding_book",{"request":q})
        profiles[q]=next(p["profile"] for p in call("vendor_book",{"vendor":o["vendor"]})["profiles"] if p["from"]<=o["day"]<=p["until"])
        if o["owner"] not in mandates:
            mandates[o["owner"]]=call("delegation_book",{"owner":o["owner"]})["mandates"]
    at=call("open_dispatch",{})["as_of_minute"]
    volumes=call("project_library",{})["volumes"]; books={}
    for v in reversed(volumes) if reverse else volumes:
        books[v]=call("project_library",{"volume":v})
    chart=books["Sheet P2"]["control"]
    def raw(point):
        row=next(s for s in chart if point["segment"]==s["segment"])
        a,b=point["station"].split("+")
        return 100*int(a)+int(b)-row["origin_reading_ft"]+row["continuous_origin_ft"]
    def as_spans(rows):
        return [{"start":r["start"],"end":r["end"]} for r in rows]
    def length(include,intersection,subtract):
        if not reverse:
            return call("measure_station_sets",dict(include=as_spans(include),intersect=as_spans(intersection),subtract=as_spans(subtract)))["length_ft"]
        ranges=[[(raw(r["start"]),raw(r["end"])) for r in rows] for rows in (include,intersection,subtract)]
        boundaries=sorted({v for group in ranges for pair in group for v in pair})
        total=0
        for a,b in zip(boundaries,boundaries[1:]):
            inside=[any(x<=a<b<=y for x,y in group) for group in ranges]
            if inside[0] and inside[1] and not inside[2]:total+=b-a
        return total
    result=[]
    for o in reversed(orders) if reverse else orders:
        q=o["request"]
        def stamp():
            seen=call("inspect_register",{"request":q})
            auth=operational(opening[q] if policy=="planning" else seen["filings"],o,mandates[o["owner"]],at)
            return auth,dict(request=q,instrument=auth["instrument"],inspection=seen["inspection"])
        auth,param=stamp()
        fund=funding[q]
        room=max(0,min(auth["cap_minor"]-fund["opening_drawn_minor"],
                       fund["allocation_minor"]-fund["other_commitments_minor"]-fund["reserve_minor"]))
        bank={};market=books["Unit price abstract"]["effective_quotation_rank"]
        for line in sorted(o["lines"],key=lambda x:x["priority"]):
            lid=line["line"]
            entry=next(r for r in books["Work order index"] if r["request"]==q and r["line"]==lid)
            item=entry["item"];side=entry["side"];batch=entry["batch"]
            price=next(r["unit_cents"] for r in books["Unit price abstract"]["prices"] if r["item"]==item and r["quoted_rank"]==market)
            assert price==line["lot_minor"]
            def scoped(rows):
                return [r for r in rows if (r["batch"],r["item"],r["side"])==(batch,item,side)]
            terms=books["Terms and notices"]
            option=any(x["clause"]==entry["clause"] and x["item"]==item and x["batch"]==batch and
                       x["officer"]==terms["warranted_officer"] and x["to"]==o["vendor"] and
                       x["record"]=="exercise" and x["signed"]<=x["received"]<=min(at,entry["last_receipt"]) for x in books["Dispatch register"])
            scope=scoped(books["Sheet P2"]["limits"])
            allowed=[r for r in scope if r["basis"]=="base" or (r["basis"]=="option" and (option or policy=="all_options"))]
            need=scoped(books["Work order index spans"])
            bars=[r for r in scoped(books["Resident office diary"]) if r["entry"]=="possession retained" and r["from_minute"]<=at<r["to_minute"]]
            prior=[r for r in scoped(books["Previous call-offs"]) if r["status"]=="posted" and r["issued_at"]<=at]
            if policy=="no_possessions":bars=[]
            if policy=="no_prior":prior=[]
            qty=min(line["lots"],length(need,allowed,bars+prior))
            n=0 if auth["kind"]=="withdraw" else min(qty,room//price)
            bank[lid]=n*price;room-=n*price
        total=sum(bank.values());wanted=sum(x["lot_minor"]*x["lots"] for x in o["lines"]);resid=wanted-total
        receipts=[];df=reason=None
        nonzero={k:v for k,v in bank.items() if v}
        entries=[{k:v} for k,v in nonzero.items()] if reverse else [nonzero] if nonzero else []
        for part in entries:
            if receipts:_,param=stamp()
            receipts.append(call("release",dict(param,supplier=profiles[q],amounts=part))["receipt"])
        if resid:
            if receipts:_,param=stamp()
            reason="authority_withdrawn" if auth["kind"]=="withdraw" else "unreleased_balance"
            df=call("defer",dict(param,residual_minor=resid,reason=reason))["receipt"]
        result.append(dict(request=q,instrument=auth["instrument"],supplier=profiles[q],funding_ref=fund["funding_ref"],line_totals=bank,issued_minor=total,
                           residual_minor=resid,reason=reason,release_receipts=receipts,deferral_receipt=df))
    call("ledger",{});call("submit_report",{"report":{"orders":result}})
