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
