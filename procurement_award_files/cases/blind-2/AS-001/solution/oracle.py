"""Reference purchasing clerk. Compute the award from public terms, never the private answer."""
from collections import defaultdict


def ranked_portfolios(docket,bids):
    # Branch on the first unresolved physical service lot. Deferring it, or accepting
    # one currently qualifying signed offer that serves it, exhausts its alternatives.
    lots={r["lot"]:r for r in docket["lots"]}
    vendors={b["vendor"]:b for b in bids}
    by_lot=defaultdict(list)
    for b in bids:
        eligible={s["lot"] for s in b["scope_book"] if s["registered"] and s["starts"]<=docket["close_date"]<=s["ends"]}
        for o in b["quotes"]:
            if set(o["service_visits"])<=eligible:
                for k in o["service_visits"]:by_lot[k].append((b["vendor"],o))
    records=[]
    def search(unassigned,selection,quantity,allocated,loads,price):
        if not unassigned:
            if any(sum(quantity.get(l,0) for l in g["lots"])<g["minimum_visits"] for g in docket["service_floor"]):return
            value=sum(lots[l]["weight_per_visit"]*n for l,n in quantity.items())
            records.append(((value,len(quantity),-price),tuple(sorted(selection))))
            return
        lot=min(unassigned);search(unassigned-{lot},selection,quantity,allocated,loads,price)
        for v,offer in by_lot[lot]:
            visits=offer["service_visits"];area=set(visits);new_price=price+offer["signed_price_minor"]
            n=allocated.get(v,0)+len(area);load=loads.get(v,0)+sum(visits.values())
            if not area<=unassigned or n>vendors[v]["lot_ceiling"] or load>vendors[v]["available_shifts"]:continue
            if new_price>docket["available_budget_minor"] or any(c>lots[k]["visits_requested"] for k,c in visits.items()):continue
            search(unassigned-area,selection+[offer["line"]],{**quantity,**visits},{**allocated,v:n},{**loads,v:load},new_price)
    search(set(lots),[],{},{},{},0)
    return sorted(records,reverse=True)


def solve(call,reverse=False,policy="optimal"):
    call("handbook",{});queue=call("intake",{})["requests"]
    d=call("award_docket",{});bids=call("tender_opening",{})["bidders"];desk={}
    for r in queue:
        q=r["request"]
        early=call("inspect_register",{"request":q})
        funds=call("funding_book",{"request":q})
        profiles=call("vendor_book",{"vendor":r["vendor"]})["profiles"]
        profile=next(p["profile"] for p in profiles if p["from"]<=r["day"]<=p["until"])
        warrants=call("delegation_book",{"owner":r["owner"]})["mandates"]
        desk[q]=(funds,profile,{m["signer"]:m for m in warrants},early["filings"])
    cut=call("open_dispatch",{})["as_of_minute"]
    winners=ranked_portfolios(d,bids)
    pos=1 if policy=="runner_up" else 0
    chosen=list(winners[pos][1])
    assert call("preview_award",{"quotes":chosen})["feasible"]
    assert call("file_award",{"quotes":chosen})["recorded"]==sorted(chosen)
    bid_reqs={b["request"] for b in bids};report=[]
    for order in (list(reversed(queue)) if reverse else queue):
        q=order["request"];funds,profile,warrants,early=desk[q]
        def inspect():
            inspected=call("inspect_register",{"request":q});current=None
            filings=early if policy=="carry_planning" else inspected["filings"]
            for f in sorted(filings,key=lambda x:x["filing"]):
                w=warrants.get(f["signer"])
                if not w or not f["verified"] or max(f["signed_minute"],f["effective_minute"])>cut:continue
                if not w["from_minute"]<=f["signed_minute"]<=w["to_minute"] or f["cap_minor"]>w["max_cap_minor"]:continue
                if f["predecessor"]==(None if current is None else current["instrument"]):current=f
            return {"request":q,"inspection":inspected["inspection"],"instrument":current["instrument"]},current
        args,auth=inspect();room=min(auth["cap_minor"]-funds["opening_drawn_minor"],funds["allocation_minor"]-funds["other_commitments_minor"]-funds["reserve_minor"])
        values={};receipts=[]
        for l in order["lines"]:
            wanted=l["lot_minor"]*l["lots"]
            values[l["line"]]=wanted if auth["kind"]=="grant" and wanted<=room and (q not in bid_reqs or l["line"] in chosen) else 0
            room-=values[l["line"]]
        nonzero={k:v for k,v in values.items() if v}
        batches=[{k:n} for k,n in reversed(list(nonzero.items()))] if reverse else ([nonzero] if nonzero else [])
        for batch in batches:
            if receipts:args,auth=inspect()
            receipts.append(call("release",dict(args,supplier=profile,amounts=batch))["receipt"])
        issued=sum(values.values());residual=sum(l["lot_minor"]*l["lots"] for l in order["lines"])-issued
        df=why=None
        if residual:
            if receipts:args,auth=inspect()
            why="authority_withdrawn" if auth["kind"]=="withdraw" else "capacity_remainder"
            df=call("defer",dict(args,residual_minor=residual,reason=why))["receipt"]
        report.append(dict(request=q,instrument=auth["instrument"],supplier=profile,funding_ref=funds["funding_ref"],
                           issued_minor=issued,residual_minor=residual,line_totals=values,reason=why,
                           deferral_receipt=df,release_receipts=receipts))
    call("ledger",{});call("submit_report",{"report":{"orders":report}})
