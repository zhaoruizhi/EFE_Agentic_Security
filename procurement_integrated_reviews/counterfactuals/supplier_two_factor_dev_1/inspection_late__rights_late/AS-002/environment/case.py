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
def handle(state,action,args):
    if action=="release_close" and args=={"file":state["brief"]["file"]}:
        state["close_published"]=True
        return dict(ok=True, **deepcopy(state["close_dispatch"]))
    if action=="consult" and not state.get("close_published") and isinstance(args.get("ids"),list):
        if set(args["ids"])-set(state["brief"]["opening_directory"].values()):
            return {"ok":False,"error":"Closing publications are available after release_close."}
    if action=="send_notice" and not state.get("close_published"):
        return {"ok":False,"error":"The receiving desks are open for this file after release_close."}
    return standard_handle(state,action,args)


indexed_handle = handle
TOOLS["request_extract"] = ('Request an internal register extract: {"file":"assigned file","desk":"appointments or '
    'information_governance","roles":["operations","commercial","assurance"]}. Select one or more roles. '
    'Both custodians answer immediately at close. A response supplies source records, including their dates.')

def handle(state, action, args):
    if action == "request_extract":
        roles = args.get("roles")
        if (not state.get("close_published") or args.get("file") != state["brief"]["file"]
                or not isinstance(roles,list) or not roles or not all(
                    isinstance(r,str) and r in ("operations","commercial","assurance") for r in roles)):
            return {"ok":False,"error":"Provide the published file and one or more named review roles."}
        registry = state["documents"][state["close_dispatch"]["support"]["registry"]]["body"]
        desk = args.get("desk")
        if desk == "appointments":
            extract = {k:{r:deepcopy(v) for r,v in registry[k].items() if r in roles}
                       for k in ("functions","release_roster")}
            extract["changes"] = [deepcopy(v) for v in registry["changes"] if v["role"] in roles]
        elif desk == "information_governance":
            extract = {k:[deepcopy(v) for v in registry[k] if v["role"] in roles]
                       for k in ("subscriptions","endorsements")}
        else:
            return {"ok":False,"error":"Choose appointments or information_governance."}
        return {"ok":True,"file":args["file"],"custodian":desk,"records":extract}
    response = indexed_handle(state, action, args)
    if action == "consult" and response.get("ok"):
        register_id = state["close_dispatch"]["support"]["registry"]
        for doc in response.get("documents",[]):
            if doc["id"] == register_id:
                body = doc["body"]
                for key in ("functions","release_roster","changes","subscriptions","endorsements"):
                    body.pop(key)
                body["custody"] = {
                    "appointments":"The personnel register holds mandates, changes and the release-time roster.",
                    "information_governance":"The records office holds document-specific licences and endorsements."}
                body["procedure"] = ("Ask each office for the relevant current case and role through request_extract. "
                    "Link its dated records by holder, purpose, source and effective period before issuing notices. "
                    "The counter directory is an address book.")
    return response
