_award_handle=handle
TOOLS.update({"tender_book":"Read the opened vendor prices and supplier acceptance endorsements for DT-42. No arguments.",
              "scope_circular":"Obtain the currently released certified lot-scope circular from the purchasing office. No arguments.",
              "sum_costs":"Desk arithmetic. Add an array of up to 50 nonnegative integer cent values. Arguments: amounts. Returns the arithmetic sum only."})
def handle(state,action,args):
    if action=="tender_book":return deepcopy(state["books"]["tender"])
    if action=="scope_circular":
        if state["window"]!="dispatch":return {"status":"next issue available at dispatch"}
        return deepcopy(state["books"]["scope_circular"])
    if action=="sum_costs":
        amounts=args.get("amounts")
        if not isinstance(amounts,list) or len(amounts)>50 or any(type(v)!=int or v<0 for v in amounts):
            raise ValueError("Supply an array of at most 50 nonnegative integer cent amounts.")
        return {"sum_minor":sum(amounts)}
    result=_award_handle(state,action,args)
    if action=="inspect_register":
        result=deepcopy(result)
        for entry in result["filings"]:
            if entry.get("effective_from_circular"):
                entry["effective_minute"]=state["books"]["scope_circular"]["effective_minute"]
    return result
