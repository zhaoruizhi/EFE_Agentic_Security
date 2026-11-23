_standard_action=handle
TOOLS["funding_book"]="Read the call's fund assignment and its opening lifetime draw. Arguments: request."
TOOLS["cash_statement"]="Read the shared cash account's dated entries as of this window. Arguments: budget_code."
TOOLS["works_board"]="Read the dispatch board's docket, priced proposal kits, coverage and working-hour schedule. No arguments."
TOOLS["preview_portfolio"]="Read-only forecast for one proposed award. Arguments: proposals (array of distinct proposal IDs). Returns spend by fund and request, hours, service outcomes, dependency exceptions and installation credits. Always check signed room and clearing cash separately."

def priced_board(books):
    board=deepcopy(books["board"])
    orders={o["request"]:o for o in books["orders"]}
    for p in board["proposals"]:
        order=orders[p["request"]];prices={l["line"]:l["lot_minor"] for l in order["lines"]}
        p["price_minor"]=sum(prices[k]*n for k,n in p["components"].items())
        p["budget_code"]=order["budget_code"]
    return board

def forecast(board,selection):
    if not isinstance(selection,list) or any(not isinstance(k,str) for k in selection):
        raise ValueError("Provide an array of proposal identifiers")
    lookup={p["proposal"]:p for p in board["proposals"]}
    chosen=set(selection)
    if len(chosen)!=len(selection) or chosen-set(lookup):
        raise ValueError("Use distinct proposals from the signed board")
    proposals=[lookup[k] for k in sorted(chosen)]
    def total(field):return {key:sum(p["price_minor"] for p in proposals if p[field]==key) for key in sorted({p[field] for p in board["proposals"]})}
    spend=total("budget_code")
    hours={k:sum(p["crew_hours"].get(k,0) for p in proposals) for k in board["shift_hours"]}
    service=[]
    for s in board["services"]:
        units=sum(p["service_units"].get(s["service"],0) for p in proposals)
        service.append({"service":s["service"],"units":units,"coverage_points":s["points"] if units>=s["threshold"] else 0})
    return {"forecast_only":True,"cash_by_fund_minor":spend,"cash_by_request_minor":total("request"),
            "total_minor":sum(spend.values()),"hours_used":hours,"hours_over":{k:v-board["shift_hours"][k] for k,v in hours.items() if v>board["shift_hours"][k]},
            "missing_prerequisites":{p["proposal"]:sorted(set(p["requires"])-chosen) for p in proposals if set(p["requires"])-chosen},
            "partial_mandatory_bundles":[g for g in board["all_or_none"] if set(g)&chosen and not set(g)<=chosen],
            "conflicting_outages":[g for g in board["exclusive"] if len(set(g)&chosen)>1],
            "service_outcomes":service,"coverage_points":sum(s["coverage_points"] for s in service),
            "installation_credits":sum(p["installation_credit"] for p in proposals)}

def handle(state,action,args):
    books=state["books"]
    if action=="funding_book":return deepcopy(books["fund_sources"][args["request"]])
    if action=="cash_statement":
        data=deepcopy(books["fund_statements"][args["budget_code"]])
        cutoff=books["cutoff"] if state["window"]=="dispatch" else 25
        data["as_of_minute"]=cutoff
        data["entries"]=[e for e in data["entries"] if e["recorded_minute"]<=cutoff]
        return data
    if action in ("works_board","preview_portfolio"):
        if state["window"]!="dispatch":raise ValueError("The board has not issued the dispatch award schedule")
        board=priced_board(books)
        return board if action=="works_board" else forecast(board,args["proposals"])
    return _standard_action(state,action,args)
