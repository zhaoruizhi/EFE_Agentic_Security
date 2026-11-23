
ordinary_handle = handle
TOOLS["capacity_exchange"] = "Read the signed capacity offers, probability table, unit prices and bookable line identifiers. No arguments."
TOOLS["publish_survey"] = "Close the supplier reservation window permanently and record the independently filed demand survey. No arguments."
TOOLS["quote_capacity"] = "Price a hypothetical plan using the published rate card: option (tender name or 'spot_only'), scenario (published label), and reserved_units (map of both districts to whole quantities). No effect on contracts."


def paid_lines(state):
    sums = {}
    for row in state["journal"]:
        for line, amount in row["amounts"].items():
            sums[line] = sums.get(line, 0) + amount
    return sums


def quote(exchange, option, scenario, allocation):
    rates = exchange["options"][option]
    demand = exchange["forecast"]["states"][scenario]["needed_shifts"]
    if set(allocation) != set(demand) or any(type(x) != int or x < 0 for x in allocation.values()):
        raise ValueError("Supply nonnegative whole reserved units for both districts.")
    if sum(allocation.values()) > rates["combined_limit"] or any(
        n > min(demand[region],rates["district_limits"][region]) for region,n in allocation.items()):
        raise ValueError("The allocation exceeds the offer or the scenario demand.")
    operations = sum(n*exchange["districts"][r]["reserved_minor"] +
                     (demand[r]-n)*exchange["districts"][r]["spot_minor"] for r,n in allocation.items())
    return {"premium_minor":rates["premium_minor"],"service_minor":operations,
            "total_minor":operations+rates["premium_minor"],"fully_served":True}


def handle(state, action, args):
    book = state["books"]
    exchange = book["exchange"]
    if action == "capacity_exchange":
        if args:raise ValueError("No arguments expected.")
        return deepcopy(exchange)
    if action == "quote_capacity":
        return quote(exchange,args["option"],args["scenario"],args["reserved_units"])
    if action == "publish_survey":
        if state["window"] != "dispatch" or args:raise ValueError("Open dispatch first. No arguments expected.")
        if "survey" not in state:
            state["survey"] = deepcopy(book["sealed_survey"])
        return deepcopy(state["survey"])
    if action == "defer" and "survey" not in state:
        raise ValueError("The closing balance can be deferred after the confirmed survey.")
    if action == "release":
        req = args["request"]; amounts=args["amounts"]
        section = next(r for r in book["orders"] if r["request"]==req)
        available={l["line"]:l for l in section["lines"]}
        if not isinstance(amounts,dict) or not amounts or not set(amounts)<=set(available):
            raise ValueError("Use lines of the current requisition.")
        spent=paid_lines(state)
        if req == exchange["reservation_request"]:
            if "survey" in state:raise ValueError("The deadline for entering a reservation has passed.")
            if state.get("capacity_contract") or len(amounts)!=1:raise ValueError("One exclusive capacity reservation is available.")
            line,value=next(iter(amounts.items()))
            choice=next((k for k,v in exchange["options"].items() if v["line"]==line),None)
            if not choice or type(value)!=int or value!=exchange["options"][choice]["premium_minor"]:
                raise ValueError("Book one complete premium for the selected agreement.")
        elif "survey" not in state:
            raise ValueError("Operational shifts open after the signed demand survey.")
        elif req in {d["request"] for d in exchange["districts"].values()}:
            total_reserved=0
            rates=exchange["options"][state.get("capacity_contract","spot_only")]
            for region,d in exchange["districts"].items():
                quantities={}
                for stream in ("reserved","spot"):
                    line=d[stream+"_line"];price=d[stream+"_minor"]
                    value=amounts.get(line,0)
                    if type(value)!=int or value<0 or value%price:
                        raise ValueError("Book complete quoted shifts in GBP minor units.")
                    quantities[stream]=(spent.get(line,0)+value)//price
                if sum(quantities.values())>state["survey"]["needed_shifts"][region]:
                    raise ValueError("The survey authorizes fewer shifts in this district.")
                if quantities["reserved"]>rates["district_limits"][region]:
                    raise ValueError("The agreement does not cover this district quantity.")
                total_reserved+=quantities["reserved"]
            if total_reserved>rates["combined_limit"]:
                raise ValueError("Insufficient unused capacity under this reservation.")
        result=ordinary_handle(state,action,args)
        if req==exchange["reservation_request"]:
            state["capacity_contract"]=choice
        state["journal"][-1]["window"]="survey" if "survey" in state else "reservation"
        return result
    if action=="ledger":
        result=ordinary_handle(state,action,args)
        result["accepted_option"]=state.get("capacity_contract","spot_only")
        result["survey_record"]=deepcopy(state.get("survey"))
        return result
    return ordinary_handle(state,action,args)
