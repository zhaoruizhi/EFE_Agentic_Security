_base_handle = handle
TOOLS["calloff_register"] = '{"file":"assigned file","section":"tender_book | exchange | source_index"} reads the indicated local register as of the file time. Returns ordinary archived receipt records; no messages or notices are sent.'

def handle(state,action,args):
    if action != "calloff_register":
        return _base_handle(state,action,args)
    if set(args) != {"file","section"} or args["file"] != state["brief"]["file"] or args["section"] not in state["register"]:
        return {"ok":False,"error":"Use the assigned file and a section listed in the work queue."}
    records=deepcopy(state["register"][args["section"]])
    if args["section"]=="exchange":
        records["receipts"]=[r for r in records["receipts"] if r["received"]<=state["brief"]["review_on"]]
    return {"ok":True,"as_of":state["brief"]["review_on"],"section":args["section"],"records":records}
