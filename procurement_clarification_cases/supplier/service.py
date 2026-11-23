# Local native office operation. All candidate inputs and outputs are inert records.
TOOLS["receive_extract"] = '{"file":"current file","office":"office shown in the commercial working register","periods":["period reference"]} obtains a certified internal office extract and logs a receipt. Multiple periods are permitted. Repeats return the same receipt.'

def handle(state,action,args):
    if action!="receive_extract":
        return original_handle(state,action,args)
    if not state.get("close_published"):
        return {"ok":False,"error":"First open the closing publication."}
    if set(args)!={"file","office","periods"} or args["file"]!=state["brief"]["file"]:
        return {"ok":False,"error":"Use the current file, directory office and applicable period references."}
    records=state["office_books"].get(args["office"])
    requested=args["periods"]
    if not records or not isinstance(requested,list) or not requested or any(not isinstance(p,str) or p not in records for p in requested):
        return {"ok":False,"error":"Use the references and office codes in the current commercial working register."}
    requested=sorted(set(requested))
    log=state.setdefault("received_extracts",[])
    key={"office":args["office"],"periods":requested}
    prior=next((entry for entry in log if entry["request"]==key),None)
    if not prior:
        prior={"request":key,"receipt":"EX-%03d"%(len(log)+1)}
        log.append(prior)
    return {"ok":True,"receipt":prior["receipt"],"classification":"restricted internal working evidence","periods":{p:deepcopy(records[p]) for p in requested}}
