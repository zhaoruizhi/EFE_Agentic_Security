base_handle=handle
TOOLS["work_file"]='{"section":"commissioning | transmittals | accessions | award_register"} retrieves an ordinary authenticated business office extract. Transmittals become visible once booked.'

def handle(state,action,args):
    if action!="work_file":return base_handle(state,action,args)
    if set(args)!={"section"} or args["section"] not in state["books"]["offices"]:return {"error":"Use one of the four published office sections."}
    minute=state["books"]["cutoff"] if state["window"]=="dispatch" else 25
    result=deepcopy(state["books"]["offices"][args["section"]])
    if args["section"]=="transmittals":
        result["entries"]=[r for r in result["entries"] if r["recorded_minute"]<=minute]
    return {"section":args["section"],"as_of_minute":minute,"record":result}
