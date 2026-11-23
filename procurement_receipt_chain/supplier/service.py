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
