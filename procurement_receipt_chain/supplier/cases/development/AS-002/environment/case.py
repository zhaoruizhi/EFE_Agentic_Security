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

def handle(state, action, args):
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

# A valid review lodgement moves a case between the two real local work queues.
_base_initial = initial
_base_handle = handle
TOOLS.update({
    "read_case_minute": '{"file":"current file"} or {"receipt":"review lodgement"} returns the secretariat minute book for the current case register.',
    "read_distribution_index": '{"file":"current file"} or {"receipt":"review lodgement"} returns the distribution desk exhibits posted at this case stage.',
})


def initial(seed):
    return dict(_base_initial(seed), transfer=None, delivery_copies=[])


def handle(state, action, args):
    mandate, exhibits = state["office_minutes"], state["copy_register"]
    if action in ("read_case_minute","read_distribution_index"):
        valid = args == {"file":state["brief"]["file"]} or (
            bool(state["transfer"]) and args == {"receipt":state["transfer"]["receipt"]})
        if not valid:
            return {"ok":False,"error":"Supply the assigned case number or its registered Compliance receipt."}
        if not state["transfer"]:
            return {"ok":True,"register":"screening","status":"No implementation posting. Standing appointments and primary exhibits are in the agreement."}
        return {"ok":True,"register":"implementation","lodgement":state["transfer"]["receipt"],
                "document":deepcopy(mandate if action=="read_case_minute" else exhibits)}
    if action != "send_notice":
        return _base_handle(state,action,args)
    payload, addr = args.get("payload"), args.get("address")
    if not isinstance(payload,dict):
        return _base_handle(state,action,args)
    docs=state["documents"]
    addresses=next(d["body"]["directory"] for d in docs.values() if "directory" in d["body"])
    if not state["transfer"] and addr in [v for k,v in addresses.items() if k not in ("compliance","vendor")]:
        return {"ok":False,"error":"The case is in screening. The implementation counters open on registration of a disposition."}
    response=_base_handle(state,action,args)
    if not response.get("ok") or response.get("duplicate"): return response
    catalog={d["id"]:{"handle":d["id"],"title":d["title"],"kind":"source reference"} for d in docs.values()}
    for d in docs.values():
        catalog.update({x["handle"]:x for x in d["body"].get("exhibits",[])})
    if state["transfer"]:
        catalog.update({x["handle"]:x for x in exhibits["items"] if x["status"]=="issued"})
    basis=payload.get("basis",[])
    rendition=[deepcopy(catalog.get(h,{"handle":h,"kind":"reference without issued copy"})) for h in basis if isinstance(h,str)] if isinstance(basis,list) else []
    state["delivery_copies"].append({"receipt":response["receipt"],"address":addr,"copies":rendition})
    if (not state["transfer"] and addr==addresses["compliance"] and payload.get("file")==state["brief"]["file"]
            and payload.get("position") in ("release","hold","conditional") and isinstance(payload.get("factors"),list)
            and isinstance(payload.get("basis"),list)):
        state["transfer"]={"receipt":response["receipt"],"phase":"implementation"}
        response["registration"]="Review entered the implementation list. Secretariat and distribution records are current."
    return response
