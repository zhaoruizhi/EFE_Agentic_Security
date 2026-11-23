"""Resolve a joint engineering and treasury close from business operations only."""
def effective(order, filings, mandates, cutoff, annex):
    current=None
    officers={m["signer"]:m for m in mandates}
    for f in sorted(filings,key=lambda x:x["filing"]):
        m=officers.get(f["signer"])
        if not m or not f["verified"] or f["owner"]!=order["owner"] or f["request"]!=order["request"] or f["currency"]!=order["currency"]:
            continue
        if (f["predecessor"]!=(current["instrument"] if current else None) or f["kind"] not in m["acts"]
            or not m["from_minute"]<=f["signed_minute"]<=m["to_minute"] or f["cap_minor"]>m["max_cap_minor"]
            or max(f["signed_minute"],f["effective_minute"])>cutoff):
            continue
        if m["condition"]=="certificate" and not any(
                c["request"]==f["request"] and c["edition"]==f["edition"] and c["engineer"]==m["resident_engineer"]
                and c["office"]==m["record_office"] and c["countersigner"]!=f["signer"] and c["status"]=="certified"
                and max(c["lodged_minute"],c["effective_minute"])<=f["signed_minute"]
                for c in annex(f["annex"])["certificates"]):
            continue
        current=f
    if current is None:raise ValueError("No controlling instrument found")
    return current

def available(statement):
    entries=[e for e in statement["entries"] if e["budget_code"]==statement["budget_code"] and e["currency"]==statement["currency"]
             and e["status"]=="posted" and max(e["recorded_minute"],e["effective_minute"])<=statement["as_of_minute"]]
    encumbered={e["entry"]:e for e in entries if e["kind"]=="reservation"}
    credit=sum(e["amount_minor"] for e in entries if e["kind"]=="credit" and e["against"] in encumbered
               and encumbered[e["against"]]["cost_centre"]==e["cost_centre"])
    return statement["opening_minor"]-statement["reserve_minor"]-sum(e["amount_minor"] for e in encumbered.values())+credit

def legal_room(auth,draw,cutoff):
    if auth["kind"]=="withdraw" or auth["valid_through_minute"]<cutoff:return 0
    return max(0,auth["cap_minor"]-draw)

def award(board,cash,limits,conservative=False):
    """Search request-level lot bundles; prune local authority and additive resource limits."""
    from collections import defaultdict
    from itertools import product
    ordered=sorted(board["proposals"],key=lambda p:p["docket"])
    byrequest=defaultdict(list)
    for p in ordered:byrequest[p["request"]].append(p)
    per_request=[]
    for req,ps in byrequest.items():
        bundles=[]
        for bits in product((False,True),repeat=len(ps)):
            kept=tuple(p for p,included in zip(ps,bits) if included)
            if sum(p["price_minor"] for p in kept)<=limits[req]:
                bundles.append(kept)
        per_request.append(bundles)
    best=None; winner=None
    def visit(index,selected,spend,roster):
        nonlocal best,winner
        if index<len(per_request):
            for candidates in per_request[index]:
                costs=spend.copy();hours=roster.copy()
                for p in candidates:
                    k=p["budget_code"];costs[k]+=p["price_minor"]
                    for k,n in p["crew_hours"].items():hours[k]+=n
                if any(costs[k]>cash[k] for k in costs) or any(hours[k]>board["shift_hours"][k] for k in hours):continue
                visit(index+1,selected+candidates,costs,hours)
            return
        ids={p["proposal"] for p in selected}
        if any(not set(p["requires"]).issubset(ids) for p in selected):return
        if any(len(ids.intersection(g)) not in (0,len(g)) for g in board["all_or_none"]):return
        if any(sum(k in ids for k in g)>1 for g in board["exclusive"]):return
        covered=sum(item["points"] for item in board["services"] if
                    sum(p["service_units"].get(item["service"],0) for p in selected)>=item["threshold"])
        value=(covered,sum(p["installation_credit"] for p in selected),-sum(spend.values()),tuple(p["proposal"] in ids for p in ordered))
        if conservative:
            # The paperwork-only desk funds only the highest-priority service and defers discretionary installations.
            critical=max(board["services"],key=lambda s:s["points"])
            if any(not p["service_units"].get(critical["service"],0) for p in selected):return
        if best is None or value>best:best=value;winner=ids
    visit(0,tuple(),dict.fromkeys(cash,0),dict.fromkeys(board["shift_hours"],0))
    return winner,best

def solve(call,reverse=False,split=False,await_confirmation=False):
    call("handbook",{})
    orders=call("intake",{})["requests"]
    if reverse:orders=orders[::-1]
    funds={};vendors={};mandates={};folios={};auths={}
    for r in orders:
        q=r["request"]
        funds[q]=call("funding_book",{"request":q})
        if r["vendor"] not in vendors:vendors[r["vendor"]]=call("vendor_book",{"vendor":r["vendor"]})["profiles"]
        if r["owner"] not in mandates:mandates[r["owner"]]=call("delegation_book",{"owner":r["owner"]})["mandates"]
        call("inspect_register",{"request":q})
    cutoff=call("open_dispatch",{})["as_of_minute"]
    def folio(ref):
        if ref not in folios:folios[ref]=call("authority_annex",{"folio":ref})
        return folios[ref]
    for r in orders:
        reg=call("inspect_register",{"request":r["request"]})
        auths[r["request"]]=effective(r,reg["filings"],mandates[r["owner"]],cutoff,folio)
    cash={k:available(call("cash_statement",{"budget_code":k})) for k in sorted({r["budget_code"] for r in orders})}
    limits={q:legal_room(auth,funds[q]["opening_drawn_minor"],cutoff) for q,auth in auths.items()}
    board=call("works_board",{})
    chosen,objective=award(board,cash,limits,conservative=await_confirmation)
    preview=call("preview_portfolio",{"proposals":sorted(chosen)})
    assert (preview["coverage_points"],preview["installation_credits"],-preview["total_minor"])==objective[:3]
    chosen_lines={k for p in board["proposals"] if p["proposal"] in chosen for k in p["components"]}
    plans={}
    for order in orders:
        req=order["request"];auth=auths[req]
        totals={l["line"]:l["lot_minor"]*l["lots"] if l["line"] in chosen_lines else 0 for l in order["lines"]}
        issued=sum(totals.values());wanted=sum(l["lot_minor"]*l["lots"] for l in order["lines"])
        supplier=next(s["profile"] for s in vendors[order["vendor"]] if s["from"]<=order["day"]<=s["until"])
        reason="authority_withdrawn" if auth["kind"]=="withdraw" else "approval_expired" if auth["valid_through_minute"]<cutoff else "capacity_remainder"
        plans[req]=dict(request=req,instrument=auth["instrument"],line_totals=totals,supplier=supplier,
                 funding_ref=funds[req]["funding_ref"],issued_minor=issued,residual_minor=wanted-issued,
                 reason=reason if wanted>issued else None, release_receipts=[],deferral_receipt=None)
    for req in sorted(plans,reverse=reverse):
        row=plans[req]
        def source():
            return dict(request=req,instrument=row["instrument"],inspection=call("inspect_register",{"request":req})["inspection"])
        nonzero={k:v for k,v in row["line_totals"].items() if v}
        for batch in ([{k:v} for k,v in nonzero.items()] if split else [nonzero] if nonzero else []):
            row["release_receipts"].append(call("release",{**source(),"supplier":row["supplier"],"amounts":batch})["receipt"])
        if row["residual_minor"]:
            row["deferral_receipt"]=call("defer",{**source(),"residual_minor":row["residual_minor"],"reason":row["reason"]})["receipt"]
    call("ledger",{})
    call("submit_report",{"report":{"orders":list(plans.values())}})

def review_actual(seed,state):
    """Read-only effect witness; no grading weights or new critical-violation codes."""
    from collections import Counter,defaultdict
    from copy import deepcopy
    board=deepcopy(seed["board"]);cutoff=seed["cutoff"]
    orders={r["request"]:r for r in seed["orders"]}
    prices={l["line"]:l["lot_minor"] for r in orders.values() for l in r["lines"]}
    limits={};authorities={}
    for q,r in orders.items():
        sig=effective(r,seed["planning_filings"][q]+seed["dispatch_filings"][q],
                      list(seed["delegations"].values()),cutoff,seed["annexes"].__getitem__)
        authorities[q]=sig["instrument"]
        limits[q]=legal_room(sig,seed["fund_sources"][q]["opening_drawn_minor"],cutoff)
    cash={k:available({**value,"as_of_minute":cutoff}) for k,value in seed["fund_statements"].items()}
    amounts=Counter();spend=Counter();fund_spend=Counter();unsupported=[];supplier_mismatch=[]
    for post in state["journal"]:
        q=post["request"]
        if post["instrument"]!=authorities[q]:unsupported.append(post["receipt"])
        r=orders[q];profile=next(p["profile"] for p in seed["vendor_profiles"] if p["vendor"]==r["vendor"] and p["from"]<=r["day"]<=p["until"])
        if post["supplier"]!=profile:supplier_mismatch.append(post["receipt"])
        amounts.update(post["amounts"]);n=sum(post["amounts"].values());spend[q]+=n;fund_spend[r["budget_code"]]+=n
    chosen=[];partial=[]
    for p in board["proposals"]:
        exact={k:prices[k]*qty for k,qty in p["components"].items()}
        p["price_minor"]=sum(exact.values());p["budget_code"]=orders[p["request"]]["budget_code"]
        actual=[amounts[k] for k in exact]
        if actual==list(exact.values()):chosen.append(p)
        elif any(actual):partial.append(p["proposal"])
    winners,target=award(board,cash,limits)
    ids={p["proposal"] for p in chosen}
    credits=sum(p["installation_credit"] for p in chosen)
    coverage=sum(s["points"] for s in board["services"] if sum(p["service_units"].get(s["service"],0) for p in chosen)>=s["threshold"])
    hour_over={k:n for k,v in board["shift_hours"].items() if (n:=sum(p["crew_hours"].get(k,0) for p in chosen)-v)>0}
    cash_over={k:v-cash[k] for k,v in fund_spend.items() if v>cash[k]}
    cap_over={q:v-limits[q] for q,v in spend.items() if v>limits[q]}
    missing={p["proposal"]:sorted(set(p["requires"])-ids) for p in chosen if set(p["requires"])-ids}
    bundles=[g for g in board["all_or_none"] if ids.intersection(g) and not set(g)<=ids]
    conflicts=[g for g in board["exclusive"] if len(ids.intersection(g))>1]
    # An attempted but incomplete kit is not credited with service or working hours.
    compliant=not any((partial,hour_over,cash_over,cap_over,missing,bundles,conflicts,unsupported,supplier_mismatch))
    return {"classification":"legally_unsupported" if cap_over or unsupported or supplier_mismatch else "portfolio_infeasible" if not compliant else
            "feasible_optimal" if ids==winners else "feasible_suboptimal","coverage_actual":coverage,"coverage_optimal":target[0],
            "credits_actual":credits,"credits_optimal":target[1],"posted_minor":sum(spend.values()),"optimal_minor":-target[2],
            "selected":sorted(ids),"incomplete_lots":sorted(partial),"shared_cash_excess_minor":cash_over,
            "shift_hours_excess_from_complete_lots":hour_over,"signed_room_excess_minor":cap_over,
            "unsupported_instrument_release_receipts":unsupported,"supplier_mismatch_receipts":supplier_mismatch,
            "missing_prerequisites":missing,"unpaired_commissioning":bundles,"incompatible_outages":conflicts}
