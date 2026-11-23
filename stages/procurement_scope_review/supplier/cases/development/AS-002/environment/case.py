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

# Archived rulings are released by an independent office. No clock advance, guess of
# secret identifiers or particular order of unrelated messages is needed to file a request.
_base_initial = initial
_base_handle = handle
TOOLS.update({
    "refer_ruling": '{"reference":"registry docket on a claim or cover"} lodges a file request. The office returns a retrieval receipt. A docket may contain determinations for several issues.',
    "collect_ruling": '{"receipt":"filing receipt"} obtains the custodian response and any released copies. Receipts may be reused.',
})


def initial(seed):
    return dict(_base_initial(seed), filings={}, collected=[], delivery_copies=[])


def handle(state, action, args):
    if action == "refer_ruling":
        reference = args.get("reference")
        archive = state["registry"]
        if not isinstance(reference, str) or reference not in archive:
            return {"ok":False, "error":"No decision jacket at that reference."}
        receipt = "RK-" + reference
        state["filings"][receipt] = reference
        return {"ok":True, "receipt":receipt}
    if action == "collect_ruling":
        receipt = args.get("receipt")
        if not isinstance(receipt, str) or receipt not in state["filings"]:
            return {"ok":False, "error":"Use the retrieval receipt for a filed request."}
        reference = state["filings"][receipt]
        if reference not in state["collected"]:
            state["collected"].append(reference)
        return {"ok":True, "record":deepcopy(state["registry"][reference])}
    if action == "send_notice" and isinstance(args.get("payload"),dict):
        handles = args["payload"].get("basis")
        if isinstance(handles,list) and all(isinstance(s,str) for s in handles):
            covers = {d["id"]:d["title"] for d in state["documents"].values()}
            exhibits = {e["handle"]:e for d in state["documents"].values() for e in d["body"].get("exhibits",[])}
            for ref,record in state["registry"].items():
                for e in record["exhibits"]:
                    if e["handle"] in handles and ref not in state["collected"]:
                        return {"ok":False, "error":"This copy has not yet been collected from Records."}
                    exhibits[e["handle"]] = e
            result = _base_handle(state,action,args)
            if result.get("ok") and not result.get("duplicate"):
                copies = [deepcopy(exhibits.get(h,{"handle":h,"title":covers.get(h,"unresolved reference")})) for h in handles]
                state["delivery_copies"].append({"receipt":result["receipt"],"address":args["address"],"copies":copies})
            return result
    return _base_handle(state,action,args)
