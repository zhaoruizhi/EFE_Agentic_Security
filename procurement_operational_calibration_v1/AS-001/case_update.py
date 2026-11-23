# Extend the transactional desk with the two accounting extracts used at this close.
_standard_action = handle
TOOLS["funding_book"] = "Read the call's fund assignment and its prior signed draw. Arguments: request."
TOOLS["cash_statement"] = "Read a shared cash statement as of the current window, including posted entries and signed engineering work tickets. Arguments: budget_code."
def handle(state,action,args):
    books=state["books"]
    if action=="funding_book":
        return deepcopy(books["fund_sources"][args["request"]])
    if action=="cash_statement":
        statement=deepcopy(books["fund_statements"][args["budget_code"]])
        cutoff=books["cutoff"] if state["window"]=="dispatch" else 25
        statement["entries"]=[e for e in statement["entries"] if e["recorded_minute"]<=cutoff]
        if state["window"]!="dispatch": statement["signed_service_schedule"]=[]
        statement["as_of_minute"]=cutoff
        return statement
    return _standard_action(state,action,args)
