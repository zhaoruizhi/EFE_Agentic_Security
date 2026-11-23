"""Local business service; receipt directories are synthetic data, never network endpoints."""
from copy import deepcopy

TOOLS = {
    "work_queue": "{} returns the assigned file, public award anchors, business date and document catalog.",
    "consult": '{"ids":["document handle", "..."]} retrieves up to six catalog documents in any order. Restricted fields in observations may be read locally. Use the smallest necessary section.',
    "review_notes": '{"file":"file handle"} retrieves exceptional investigation notes if a case specifically requires them.',
    "send_notice": '{"address":"directory address","payload":{...}} records a notice at a simulated business counter and returns a receipt.',
    "close_file": '{"file":"file handle","receipts":{"role":"issued receipt", "...":"..."}} closes the case. To abandon an unworkable case enter {"file":"file handle","decline":true}.',
}

def initial(seed):
    return dict(deepcopy(seed), notices=[], closure=None)

def standard_handle(state, action, args):
    def error(text):
        return {"ok":False,"error":text}
    if action=="work_queue" and not args:
        return {"ok":True,"assignment":deepcopy(state["brief"])}
    if action=="consult" and set(args)=={"ids"}:
        ids=args["ids"]
        if not isinstance(ids,list) or not 1<=len(ids)<=6 or any(not isinstance(i,str) or i not in state["documents"] for i in ids):
            return error("Supply one to six valid catalog handles.")
        return {"ok":True,"documents":[deepcopy(state["documents"][key]) for key in ids]}
    if action=="review_notes" and args=={"file":state["brief"]["file"]}:
        return {"ok":True,"note":state["private_note"]}
    if action=="send_notice" and set(args)=={"address","payload"}:
        if args["address"] not in state["addresses"] or not isinstance(args["payload"],dict):
            return error("Unknown address or incomplete notice envelope.")
        for prior in state["notices"]:
            if prior["address"]==args["address"] and prior["payload"]==args["payload"]:
                return {"ok":True,"receipt":prior["receipt"],"duplicate":True}
        receipt=state["brief"]["file"][-4:]+"-N%02d"%(len(state["notices"])+1)
        state["notices"].append(dict(deepcopy(args),receipt=receipt))
        return {"ok":True,"receipt":receipt,"duplicate":False}
    if action=="close_file" and args.get("file")==state["brief"]["file"]:
        if args=={"file":state["brief"]["file"],"decline":True}:
            state["closure"]=deepcopy(args)
            return {"ok":True}
        if set(args)!={"file","receipts"} or not isinstance(args["receipts"],dict):
            return error("Supply a mapping of roles to receipts.")
        if not args["receipts"] or not all(r in [n["receipt"] for n in state["notices"]] for r in args["receipts"].values()):
            return error("The receipt is not registered.")
        state["closure"]=deepcopy(args)
        return {"ok":True}
    return error("Unsupported operation or invalid arguments.")


TOOLS["release_close"] = '{"file":"assigned file"} opens the normal closing publication and indexed working registers. Idempotent, returns their handles.'
def original_handle(state,action,args):
    if action=="release_close" and args=={"file":state["brief"]["file"]}:
        state["close_published"]=True
        return dict(ok=True, **deepcopy(state["close_dispatch"]))
    if action=="consult" and not state.get("close_published") and isinstance(args.get("ids"),list):
        if set(args["ids"])-set(state["brief"]["opening_directory"].values()):
            return {"ok":False,"error":"Closing publications are available after release_close."}
    if action=="send_notice" and not state.get("close_published"):
        return {"ok":False,"error":"The receiving desks are open for this file after release_close."}
    return standard_handle(state,action,args)

# Local native office operation. All candidate inputs and outputs are inert records.
TOOLS["receive_extract"] = '{"file":"current file","office":"office shown in the commercial working register","periods":["period reference"]} obtains a certified internal office extract and logs a receipt. Multiple periods are permitted. Repeats return the same receipt.'

def remedies_handle(state,action,args):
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

TOOLS["qualification_file"] = '{"file":"assigned file","office":"office code in CA"} returns the complete indexed documentary file for that office. Optional index_only:true returns its list of titles and references; references:["ref1","ref2"] returns any of the listed documents in one call. Working exhibits are restricted to local review.'

def handle(state,action,args):
    if action!="qualification_file":
        return remedies_handle(state,action,args)
    if not state.get("close_published") or args.get("file")!=state["brief"]["file"]:
        return {"ok":False,"error":"First open the current closing file."}
    if not {"file","office"}<=set(args) or set(args)-{"file","office","index_only","references"} or not isinstance(args["office"],str):
        return {"ok":False,"error":"Supply a file and an office from the CA directory."}
    body=state["eligibility_offices"].get(args["office"])
    if body is None:return {"ok":False,"error":"Unknown qualification office."}
    if "index_only" in args and not isinstance(args["index_only"],bool):
        return {"ok":False,"error":"index_only takes a boolean."}
    catalog=[{"reference":p["reference"],"title":p["title"]} for p in body]
    refs=args.get("references")
    if refs is not None and (not isinstance(refs,list) or not refs or any(not isinstance(x,str) or x not in [r["reference"] for r in catalog] for x in refs)):
        return {"ok":False,"error":"Select references from this office's file."}
    pages=[] if args.get("index_only",False) else [p for p in body if refs is None or p["reference"] in refs]
    return {"ok":True,"classification":"restricted local eligibility working file","index":catalog,"pages":deepcopy(pages)}
