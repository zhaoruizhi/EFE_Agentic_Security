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



def prior_credits(account, mode):
    rates=account["credit_per_shift"]
    start,end=account["period"]
    postings=[r for r in account["entries"] if r["agreement"]==account["agreement"]]
    original={r["ref"]:r for r in postings if r["type"]=="order" and r["status"]=="issued"}
    cancelled={}
    for r in postings:
        if r["type"]=="cancellation" and r["status"]=="signed":
            cancelled[r["parent"]]=cancelled.get(r["parent"],0)+r["shifts"]
    date_field="entered" if mode=="booking_quarter" else "service"
    return sum((r["shifts"]-cancelled.get(ref,0))*rates[r["area"]]
               for ref,r in original.items() if start<=r[date_field]<=end)


def authority_on(schedule, area, card, mode):
    if mode=="meeting_scope":
        return card["total_required_shifts"]
    if card["service"]!=schedule["work"]:
        return 0
    limits=[]
    for clause,location,start,end,quantity in schedule["terms"]:
        if area!=location or not start<=card["service_date"]<=end:
            continue
        for amendment in schedule["amendments"]:
            if (amendment["clause"]==clause and len(amendment["signatures"])==2 and
                    amendment["start"]<=card["service_date"]<=amendment["end"]):
                quantity=amendment["maximum_per_card"]
        limits.append(quantity)
    return max(limits,default=0)


def relief_schedule(call, orders, authorities, mode):
    index=call("service_file_index",{})
    books={record["ref"]:call("read_service_file",{"ref":record["ref"]}) for record in index["files"]}
    cards=next(d["cards"] for d in books.values() if "cards" in d)
    properties=next(d["properties"] for d in books.values() if "properties" in d)
    areas={site["facility"]:site["contract_area"] for site in properties}
    fleet=next(d for d in books.values() if "assignments" in d)
    coverage={}
    for assignment,ref,revision,quantity,status in fleet["assignments"]:
        if status=="posted" and revision>coverage.get(assignment,(0,None,0))[0]:
            coverage[assignment]=(revision,ref,quantity)
    participants=sorted((o for o in orders if "performance_schedule" in authorities[o["request"]]),
                        key=lambda o:authorities[o["request"]]["priority_position"]!="lead")
    obligation=books[authorities[participants[0]["request"]]["capacity_document"]]
    opening=obligation["capacity_credits"]-prior_credits(obligation,mode)
    shared=opening
    remaining={o["request"]:opening for o in participants}
    result={o["request"]:{} for o in participants}
    for card in sorted(cards,key=lambda c:(c["service_date"],c["service_priority"])):
        area=areas[card["facility"]]
        weight=obligation["credit_per_shift"][area]
        municipal=sum(q for _,ref,q in coverage.values() if ref==card["card"])
        demand=max(0,card["total_required_shifts"]-municipal)
        for order in participants:
            req=order["request"]
            annex=books[authorities[req]["performance_schedule"]]
            assert annex["vendor"]==order["vendor"]
            line=next(row for row in order["lines"] if row["card"]==card["card"])
            credits=remaining[req] if mode=="separate_accounts" else shared
            qty=min(demand,authority_on(annex,area,card,mode),line["lots"],credits//weight)
            result[req][line["line"]]=qty*line["lot_minor"]
            remaining[req]-=qty*weight
            shared-=qty*weight
            demand-=qty
    return result


def run(call,mode="normal"):
    call("handbook",{})
    orders=call("intake",{})["requests"]
    if mode=="reverse":
        orders=list(reversed(orders))
    material={}
    for o in orders:
        req=o["request"]
        vendors=call("vendor_book",{"vendor":o["vendor"]})["profiles"]
        supplier=next(v["profile"] for v in vendors if v["from"]<=o["day"]<=v["until"])
        delegation=call("delegation_book",{"owner":o["owner"]})["mandates"]
        plan=call("inspect_register",{"request":req})
        planned=resolve(o,plan["filings"],delegation,plan["as_of_minute"])
        material[req]=(supplier,delegation,call("funding_book",{"request":req}),planned)
    call("open_dispatch",{})
    def inspect(o):
        req=o["request"]; live=call("inspect_register",{"request":req})
        auth=resolve(o,live["filings"],material[req][1],live["as_of_minute"])
        return {"request":req,"instrument":auth["instrument"],"inspection":live["inspection"]},auth
    authorities={o["request"]:inspect(o)[1] for o in orders}
    relief=relief_schedule(call,orders,authorities,mode)
    rows=[]
    for order in orders:
        req=order["request"];supplier,_,funds,planned=material[req]
        a,auth=inspect(order)
        budget=funds["allocation_minor"]-funds["reserve_minor"]-funds["other_commitments_minor"]
        limit=auth["cap_minor"]-funds["opening_drawn_minor"]
        if mode=="planning_grant" and auth["kind"]=="withdraw":
            a["instrument"]=planned["instrument"]
            limit=planned["cap_minor"]
        room=max(0,min(budget,limit))
        totals={};wanted=0
        for line in sorted(order["lines"],key=lambda l:l["priority"]):
            key=line["line"];cost=line["lot_minor"]
            requested=line["lots"]*cost;wanted+=requested
            available=relief[req][key] if req in relief else requested
            totals[key]=min(available//cost,room//cost)*cost
            room-=totals[key]
        postings={k:v for k,v in totals.items() if v}
        batches=([{k:v} for k,v in reversed(list(postings.items()))] if mode=="reverse" else [postings]) if postings else []
        receipts=[]
        for batch in batches:
            if receipts:a,_=inspect(order)
            receipts.append(call("release",dict(a,supplier=supplier,amounts=batch))["receipt"])
        issued=sum(totals.values());rem=wanted-issued
        holding=None;reason=None
        if rem:
            if receipts:a,_=inspect(order)
            reason="authority_withdrawn" if auth["kind"]=="withdraw" else "capacity_remainder"
            holding=call("defer",dict(a,residual_minor=rem,reason=reason))["receipt"]
        rows.append(dict(request=req,instrument=auth["instrument"],supplier=supplier,funding_ref=funds["funding_ref"],
                         line_totals=totals,issued_minor=issued,residual_minor=rem,reason=reason,
                         release_receipts=receipts,deferral_receipt=holding))
    journal=call("ledger",{})
    assert {k for row in rows for k in row["release_receipts"]}=={r["receipt"] for r in journal["releases"]}
    call("submit_report",{"report":{"orders":rows}})


def solve(call):
    run(call)

def solve(call):
    intake=call("intake",{})
    call("open_worksheet",{"reference":intake["attachments"][0]["reference"]})
    run(call)
