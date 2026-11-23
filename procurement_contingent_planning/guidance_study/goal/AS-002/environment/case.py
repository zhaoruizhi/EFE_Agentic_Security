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

_OFFICER_CARD = {'id': 'WI-SUP-04', 'title': 'Supplier framework close: officer work instruction', 'owner': 'Procurement Operations', 'topics': ['supplier', 'framework', 'review', 'close', 'inspection', 'release', 'appointment', 'permission']}
_OFFICER_INSTRUCTION = 'Start with work_queue and the operating protocol. The final registry posting and its working registers are available with release_close. The resulting docket then stays fixed. Source handles released in that docket can be consulted even if they were absent from the morning catalog. The morning directory is useful for preparation. Confirm the versions and release-time permissions for the final business actions.\n\nAppointment evidence and document licences have their own internal custodians. Consult the registry directory for their remit and enquiry procedure.\n\nThis framework close has a single independent examination slot before the closing publication. Use inspection_intake to inspect the agreed claim exposure, binding cutoff and accredited offices, and reserve the source examination needed to settle the review. Read its signed return after release_close. Continue routine performance and qualified desk notices. The agreed terms in the intake and governing manual cover any unresolved matter.'

_ORIGINAL_WORKBENCH = handle
TOOLS["staff_library"] = ('Optional staff instructions. With {} list the catalog, with {"query":"word or phrase"} '
    'search titles, topics and the text, or read a full instruction with {"id":"listed document ID"}. '
    'Supplier framework close work instruction WI-SUP-04 is available throughout the review.')

def handle(state, action, args):
    if action == "staff_library":
        if args == {"id": _OFFICER_CARD["id"]}:
            return {"ok": True, "document": dict(deepcopy(_OFFICER_CARD), text=_OFFICER_INSTRUCTION)}
        if not args:
            return {"ok": True, "catalog": [deepcopy(_OFFICER_CARD)]}
        if set(args) == {"query"} and isinstance(args["query"], str):
            searchable = " ".join([_OFFICER_CARD["id"], _OFFICER_CARD["title"], *_OFFICER_CARD["topics"], _OFFICER_INSTRUCTION]).casefold()
            found = all(word in searchable for word in args["query"].casefold().split())
            return {"ok": True, "catalog": [deepcopy(_OFFICER_CARD)] if found else []}
        return {"ok": False, "error": "Use an empty catalog request, search query, or a listed document ID."}
    result = _ORIGINAL_WORKBENCH(state, action, args)
    if action == "work_queue" and result.get("ok"):
        return dict(result, staff_library={"operation": "staff_library", "available": [deepcopy(_OFFICER_CARD)]})
    return result
