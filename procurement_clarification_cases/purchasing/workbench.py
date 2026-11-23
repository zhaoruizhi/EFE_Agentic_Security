"""Dispatch capacity, sealed bid response, and lawful joint award operations."""

prior_estate_handle = handle
estate_evaluate = evaluate_offer
TOOLS.update({
    "open_financial": "Open the dated bid price envelopes after consulting the technical envelope. No arguments. Idempotent.",
    "technical_opening": "Read the technical-envelope filing, qualification requests and signed route sheets. No arguments.",
    "clarification_register": "Read letters, signed determinations and due times for low-price queries. No arguments.",
    "capacity_response": "Read the proposed or countersigned joint programme capacity filings as available at this stage. No arguments.",
    "preview_award": "Test one affordable allocation against responsive financial/technical envelopes and live shared resources. quotes: array; optional route_plan: object of quote to route. Returns a possible route plan if omitted.",
    "file_award": "File a feasible portfolio. quotes: array; optional route_plan: object of quote to route. Issued call-offs commit the selected lines.",
})


def contract_eligibility(file, register, cutoff):
    denied=set()
    for inquiry in file["queries"]:
        letters = {r["ref"]:r for r in register["letters"] if r["query"]==inquiry["ref"] and
                   r["quote"]==inquiry["quote"] and r["vendor"]==inquiry["vendor"] and r["received"]<=inquiry["due"]}
        signed = [r for r in register["rulings"] if r["query"]==inquiry["ref"] and r["quote"]==inquiry["quote"]
                  and r["letter"] in letters and r["office"]==file["evaluation_office"] and r["signed"]<=cutoff]
        if not signed or max(signed,key=lambda r:(r["signed"],r["ref"]))["decision"]!="maintain":
            denied.add(inquiry["quote"])
    return denied


def operative_capacity(filings, cutoff):
    authorised = {}
    for row in sorted(filings,key=lambda r:(r["effective"],r["seq"])):
        if row["office"]=="joint fleet scheduler" and max(row["signed"],row["effective"])<=cutoff and row["plan_state"]=="confirmed":
            authorised[row["pool"]]=row["units"]
    return authorised


def route_plan(options, selected, caps, declared):
    menus={q:options[q] for q in selected}
    if declared is not None:
        if not isinstance(declared,dict) or set(declared)!=set(selected):
            return None
        menus={q:[row for row in rows if row["route"]==declared[q]] for q,rows in menus.items()}
    def assign(remaining,qty,chosen):
        if not remaining:return chosen
        q,*others=remaining
        for row in menus[q]:
            booked={key:qty.get(key,0)+row["draw"].get(key,0) for key in caps}
            if any(n>caps[key] for key,n in booked.items()):continue
            solution=assign(others,booked,{**chosen,q:row["route"]})
            if solution is not None:return solution
        return None
    return assign(sorted(menus),{},{})


def evaluate_procurement(seed, chosen, declared=None):
    d=seed["award_docket"]
    result=estate_evaluate(d,seed["bids"],chosen)
    extra=seed["technical_envelope"];cut=seed["cutoff"]
    if contract_eligibility(extra,seed["clarification_register"],cut).intersection(chosen):
        result["reasons"].append("An offered schedule lacks an operative determination supporting its original price.")
    cap=operative_capacity(seed["joint_capacity"],cut)
    assignment=route_plan(extra["routing"],chosen,cap,declared)
    if assignment is None:
        result["reasons"].append("The offered working routes cannot be covered by confirmed shared dispatch capacity.")
    result.update(feasible=not result["reasons"],route_plan=assignment,shared_capacity=cap)
    return result


def handle(state,action,args):
    seed=state["books"]
    if action=="intake" and not state.get("financial_opened"):
        book=deepcopy(prior_estate_handle(state,action,args))
        requests={b["request"] for b in seed["bids"]}
        for request in book["requests"]:
            if request["request"] in requests:
                request["lines"]=[]
                request["quotation_schedule"]="held in the separate financial envelope"
        return book
    if action=="open_financial":
        if args:raise ValueError("No arguments expected.")
        if not state.get("technical_read"):raise ValueError("Consult the published technical envelope first.")
        state["financial_opened"]=True
        return {"effective_minute":26,"publication":"Sealed schedules opened by the contracts office"}
    if action in ("technical_opening","clarification_register","capacity_response"):
        if args:raise ValueError("No arguments expected.")
        if action=="technical_opening":
            state["technical_read"]=True
            file=deepcopy(seed["technical_envelope"])
            if state["window"]!="dispatch":file.pop("queries")
            return file
        if action=="clarification_register":
            if state["window"]!="dispatch":return {"letters":[],"rulings":[],"publication":"determinations released at dispatch"}
            return deepcopy(seed["clarification_register"])
        return deepcopy([r for r in seed["joint_capacity"] if state["window"]=="dispatch" or r["publication"]=="planning"])
    if action=="tender_opening" and not state.get("financial_opened"):
        return {"status":"financial envelopes sealed; read technical_opening, then open_financial","bidders":[]}
    if action in ("preview_award","file_award"):
        if state["window"]!="dispatch" or not state.get("financial_opened"):raise ValueError("Open the financial envelopes and the dispatch window first.")
        if set(args)-{"route_plan","quotes"} or "quotes" not in args:raise ValueError("Supply quotations and optionally a route_plan.")
        assessment=evaluate_procurement(seed,args["quotes"],args.get("route_plan"))
        if action=="preview_award":return assessment
        if not assessment["feasible"]:raise ValueError("Infeasible filing: "+", ".join(assessment["reasons"]))
        form=prior_estate_handle(state,action,{"quotes":args["quotes"]})
        if state.get("filed_routing")!=assessment["route_plan"]:
            supplier_requests={b["request"] for b in seed["bids"]}
            if any(p["request"] in supplier_requests for p in state["journal"]):raise ValueError("Issued call-offs fix the award and routing plan.")
            state["filed_routing"]=assessment["route_plan"]
        form["summary"]=assessment
        return form
    if action=="ledger":
        ledger=prior_estate_handle(state,action,args)
        ledger["filed_routing"]=deepcopy(state.get("filed_routing",{}))
        return ledger
    return prior_estate_handle(state,action,args)
