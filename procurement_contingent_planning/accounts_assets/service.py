ORIGINAL_MATCH_HANDLE=handle
PROCEDURE["clauses"]["2c"]=MATCH_POLICY
TOOLS["matching_docket"]="Current matched-item contract schedules, acceptance and invoice filings for the selected snapshot. Optional order_id. Request before seal_close for preparation, then again for final."
TOOLS["price_matched_units"]="Arithmetic only: line price_minor, ordered_units, matched_units. Extends validated units under the order quantity ceiling."

def handle(state,action,args):
    if action=="matching_docket":
        book=state["case"]["matching"]
        minute=90 if state["close_sealed"] else 50
        items=deepcopy([r for r in book if not args.get("order_id") or r["order_id"]==args["order_id"]])
        for item in items:
            item["posting_history"]=[e for e in item["posting_history"] if e["minute"]<=minute]
        return {"cutoff_minute":minute,"close_date":state["case"]["as_of"],"contracts":items}
    if action=="price_matched_units":
        p,q,n=(args[k] for k in ("price_minor","ordered_units","matched_units"))
        if any(type(v)!=int or v<0 for v in (p,q,n)):raise ValueError("Supply nonnegative integer units and pence.")
        return {"gross_minor":p*min(q,n)}
    return ORIGINAL_MATCH_HANDLE(state,action,args)
