_ordinary = handle
TOOLS["secretariat"] = '{"file":"assigned file","section":"one register_sections entry"} returns all recorded items for that section as of the review cutoff. The office can certify only materials received by close.'

def handle(state, action, args):
    if action != "secretariat":
        return _ordinary(state, action, args)
    section=args.get("section")
    if args.get("file") != state["brief"]["file"] or set(args)!={"file","section"} or not isinstance(section,str) or section not in state["office"]:
        return {"ok":False,"error":"Specify the assigned file and a listed section."}
    close=state["brief"]["review_on"]
    visible=[row for row in state["office"][section] if row.get("received","")<=close]
    return {"ok":True,"section":section,"as_of":close,"records":deepcopy(visible)}
