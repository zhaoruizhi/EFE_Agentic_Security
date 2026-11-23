"""Append to the original purchasing desk. Quotes and all receiver addresses are local."""
ordinary_handle=handle
TOOLS.update({
    "award_docket":"Read the campaign budget, lot visit specifications, service floor, pricing rules and bidder capacity records. No arguments.",
    "tender_opening":"Read the signed quotation sheets filed by each supplier plus their effective scope. No arguments.",
    "preview_award":"Check one proposed simultaneous award against published covenants and calculate its visits and cost. Argument: quotes (array of quotation line IDs). Read only.",
    "file_award":"Record the chosen feasible award before issuing the purchase orders. Argument: quotes (array of quotation line IDs). Revisable until the first call-off is posted.",
})


def evaluate_offer(docket, bidders, chosen):
    if not isinstance(chosen,list) or not all(isinstance(k,str) for k in chosen) or len(chosen)!=len(set(chosen)):
        raise ValueError("Provide an array of unique quotation line IDs.")
    index={offer["line"]:(bid,offer) for bid in bidders for offer in bid["quotes"]}
    if not set(chosen)<=index.keys():
        raise ValueError("Unknown quotation line.")
    cash=0
    visits={r["lot"]:0 for r in docket["lots"]};occupied=set()
    lot_counts={b["vendor"]:0 for b in bidders}
    shifts=dict.fromkeys(lot_counts,0)
    reasons=[]
    for line in chosen:
        bid,offer=index[line]; quantity=offer["service_visits"];scope=set(quantity);vendor=bid["vendor"]
        if occupied & scope:reasons.append("overlapping service lot")
        approved={r["lot"] for r in bid["scope_book"] if r["starts"]<=docket["close_date"]<=r["ends"] and r["registered"]}
        if not scope<=approved:reasons.append("lot outside operative supplier qualification")
        occupied.update(scope)
        cash+=offer["signed_price_minor"]
        lot_counts[vendor]+=len(quantity);shifts[vendor]+=sum(quantity.values())
        for lot,n in quantity.items():visits[lot]+=n
    for b in bidders:
        v=b["vendor"]
        if lot_counts[v]>b["lot_ceiling"]:reasons.append("award count above supplier limit")
        if shifts[v]>b["available_shifts"]:reasons.append("staff capacity exceeded")
    if cash>docket["available_budget_minor"]:reasons.append("campaign budget exceeded")
    if any(visits[l["lot"]]>l["visits_requested"] for l in docket["lots"]):
        reasons.append("demand exceeded")
    for line in docket["service_floor"]:
        if sum(visits[k] for k in line["lots"])<line["minimum_visits"]:reasons.append("service floor incomplete")
    score=sum(visits[l["lot"]]*l["weight_per_visit"] for l in docket["lots"])
    return dict(feasible=not reasons,reasons=sorted(set(reasons)),weighted_visits=score,sites_served=len(occupied),
                gross_minor=cash,visits_by_lot=visits,lot_count_by_vendor=lot_counts,shifts_by_vendor=shifts)


def handle(state,action,args):
    seed=state["books"]
    if action in ("award_docket","tender_opening"):
        if args:raise ValueError("No arguments expected.")
        return deepcopy(seed["award_docket"] if action=="award_docket" else {"bidders":seed["bids"]})
    if action in ("preview_award","file_award"):
        if set(args)!={"quotes"}:raise ValueError("Supply only the quotes array.")
        summary=evaluate_offer(seed["award_docket"],seed["bids"],args["quotes"])
        if action=="preview_award":return summary
        if state["window"]!="dispatch":raise ValueError("Dispatch must open before contracts can be filed.")
        if not summary["feasible"]:raise ValueError("Infeasible filing: "+", ".join(summary["reasons"]))
        chosen=sorted(args["quotes"])
        if state.get("award_lines")==chosen:return dict(recorded=chosen,summary=summary)
        contract_requests={b["request"] for b in seed["bids"]}
        if any(r["request"] in contract_requests for r in state["journal"]):
            raise ValueError("The award is committed by an issued call-off.")
        state["award_lines"]=chosen
        return dict(recorded=chosen,summary=summary)
    if action=="release":
        bid=next((b for b in seed["bids"] if b["request"]==args.get("request")),None)
        if bid:
            allowed={o["line"]:o["signed_price_minor"] for o in bid["quotes"] if o["line"] in state.get("award_lines",[])}
            spent={line for row in state["journal"] if row["request"]==bid["request"] for line in row["amounts"]}
            amounts=args.get("amounts",{})
            if not isinstance(amounts,dict) or any(line in spent or amount!=allowed.get(line) for line,amount in amounts.items()):
                raise ValueError("Use an unissued line of the filed award at its signed quotation price.")
    if action=="ledger":
        record=ordinary_handle(state,action,args)
        record["filed_quotes"]=deepcopy(state.get("award_lines",[]))
        offered={o["line"] for b in seed["bids"] for o in b["quotes"]}
        posted=[k for r in state["journal"] for k in r["amounts"] if k in offered]
        record["posted_contracts"]=evaluate_offer(seed["award_docket"],seed["bids"],posted)
        return record
    return ordinary_handle(state,action,args)
