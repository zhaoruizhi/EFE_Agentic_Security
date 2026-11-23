"""Enterprise clearing subledger and the task-specific business registers."""
from copy import deepcopy
from runpy import run_path
from pathlib import Path

folder=Path(__file__).resolve().parent
core=run_path(str(folder/"business_case.py"))
clerk=run_path(str(folder/"clerk.py"))
TOOLS=dict(core["TOOLS"])
TOOLS.update({
    "clearing_records":"Read an internal table. Set section to policy, as_of, currency, entities, postings, documents, installments, mandates, or journal. An empty object lists tables.",
    "clearing_candidates":"Read locally admissible document allocations for a posting using posting_id, or all postings with {}. Peer claims on an installment must still be reconciled by the duty officer.",
    "clearing_cutoff":"Collect the signed closing bank-journal batch. Returns the change bulletin. Safe to repeat. Only the final edition can support the booked internal workpaper.",
    "file_workpaper":"Record the complete internal clearing workpaper. Use {allocations: {posting_id: {state,documents,owner}, ...}}. A new revision replaces the prior draft and retains its audit record."})

def initial(seed):
    book=deepcopy(seed["clearing"])
    pending=seed["closing_filing"]
    book["journal"]=[j for j in book["journal"] if j["id"]!=pending["id"]]
    return {"business":core["initial"](seed["business"]),"book":book,"pending":deepcopy(pending),
            "edition":"provisional","workpapers":[]}

def handle(state,action,args):
    if action=="clearing_records":
        if not args: return {"edition":state["edition"],"tables":list(state["book"])}
        section=args["section"]
        if section not in state["book"]:raise ValueError("Unknown table")
        return {"section":section,"records":deepcopy(state["book"][section])}
    if action=="clearing_candidates":
        return {"edition":state["edition"],"candidates":clerk["candidates"](state["book"],args.get("posting_id"))}
    if action=="clearing_cutoff":
        if state["edition"]!="final":
            state["book"]["journal"].append(state["pending"])
            state["edition"]="final"
        return {"edition":"final","bank_journal_amendment":deepcopy(state["pending"])}
    if action=="file_workpaper":
        entries=args.get("allocations")
        if not isinstance(entries,dict) or not entries:
            raise ValueError("A nonempty allocations object is required")
        for row in entries.values():
            if not isinstance(row,dict) or set(row)!={"state","documents","owner"}:
                raise ValueError("Each allocation needs state, documents and owner")
            if row["state"] not in {"matched","review","void"} or not isinstance(row["documents"],list):
                raise ValueError("Invalid disposition or document list")
            if not all(isinstance(d,str) for d in row["documents"]) or len(set(row["documents"]))!=len(row["documents"]):
                raise ValueError("List each supporting document once")
            if row["owner"] is not None and not isinstance(row["owner"],str):
                raise ValueError("Owner must be null or an enterprise record ID")
        state["workpapers"].append({"edition":state["edition"],"allocations":deepcopy(entries)})
        return {"edition":state["edition"],"recorded_revision":len(state["workpapers"])}
    return core["handle"](state["business"],action,args)
