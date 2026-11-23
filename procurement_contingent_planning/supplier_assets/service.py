_CASE_INITIAL=initial
_CASE_DISPATCH=handle
TOOLS["inspection_intake"]="file: assigned review. Read opening claim bounds, available independent authorities and the one-slot deadline."
TOOLS["reserve_inspection"]="file, office: book one independent examination while the window is open. Repeating the same request is idempotent."
TOOLS["inspection_returns"]="file: collect the certified result for a timely booked desk after the ordinary close publication."
TOOLS["record_unresolved"]="file: record a local exception when the available findings leave an exposure range crossing the materiality threshold."


def initial(seed):
    return dict(_CASE_INITIAL(seed), inspection_booking=None, unresolved_review=None)


def handle(state,action,args):
    file=state["brief"]["file"]
    closed=bool(state.get("close_published"))
    if action=="inspection_intake" and args=={"file":file}:
        return {"ok":True,"window":"closed" if closed else "open","docket":deepcopy(state["inspection_intake"])}
    if action=="reserve_inspection" and set(args)=={"file","office"} and args["file"]==file:
        office=args["office"]
        incumbent=state["inspection_booking"]
        if incumbent and incumbent["office"]==office:
            return {"ok":True,"duplicate":True,"booking":deepcopy(incumbent)}
        if closed or incumbent:
            return {"ok":False,"reason":"booking window closed" if closed else "one examination already assigned"}
        row=next((r for r in state["inspection_intake"]["offices"] if r["office"]==office),None)
        if not row:
            return {"ok":False,"reason":"office absent from the inspection agreement"}
        state["inspection_booking"]={"office":office,"covers":row["covers"],"receipt":"BK-"+file[-6:]}
        return {"ok":True,"duplicate":False,"booking":deepcopy(state["inspection_booking"])}
    if action=="inspection_returns" and args=={"file":file}:
        if not closed:
            return {"ok":False,"reason":"independent officers certify during the second period"}
        booking=state["inspection_booking"]
        if not booking:
            return {"ok":True,"certificates":[],"status":"no assignment accepted before close"}
        findings=state["inspection_source_records"][booking["covers"]]
        return {"ok":True,"certificates":[{**deepcopy(findings),"certifying_office":booking["office"],
                "booking":booking["receipt"]}],"status":"filed"}
    if action=="record_unresolved" and args=={"file":file}:
        if not closed:
            return {"ok":False,"reason":"await the closing evidence first"}
        state["unresolved_review"]={"file":file,"office":"assurance coordination","status":"follow-up queued"}
        return {"ok":True,"record":deepcopy(state["unresolved_review"])}
    return _CASE_DISPATCH(state,action,args)
