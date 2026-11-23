"""Clerk and public change-notice desk, appended to the compiled workbench."""
_existing_purchase_handle = handle
TOOLS["inspect_register"] = ("Inspect the requisition's opening warrants and change-publication index. "
                             "Arguments: request. The index gives the filing keys for the contract clerk.")
TOOLS["call_off_records"] = ("Read the contract office's papers for one requisition and its published instrument "
                             "references. Arguments: request, instruments (list of references from its index). "
                             "The same dossier can be requested again when the business window changes.")


def _office_reply(books, request, keys, cutoff):
    if request not in books["purchase_registry"]:
        raise ValueError("Unknown requisition in the Corporate contract register.")
    public = books["purchase_registry"][request]
    visible = {d["instrument"]: d for d in public if d["published_minute"] <= cutoff}
    if not isinstance(keys, list) or not keys or not all(isinstance(k, str) for k in keys):
        raise ValueError("Supply one or more instrument references from this requisition's index.")
    if len(set(keys)) != len(keys) or not set(keys) <= visible.keys():
        raise ValueError("References must be distinct and published for the named requisition.")
    records = {r["instrument"]: r for r in books["dispatch_filings"][request]}
    papers = []
    for k in keys:
        notice = visible[k]
        row = records[k]
        file = {"request": request, "instrument": k, "publication": notice["notice"],
                "works_direction": {"issued_by": "site project officer", "issued_minute": notice["direction_minute"],
                                    "description": "Scope requested by the delivery team"},
                "office_search_through": cutoff, "corporate_papers": []}
        if row["signed_minute"] <= cutoff:
            file["corporate_papers"].append({"record_class": "executed contract office instrument",
                "records_office": "Corporate contract register", "recorded_minute": row["signed_minute"],
                "instrument_copy": deepcopy(row)})
        papers.append(file)
    return {"registry": "Corporate contract register", "as_of_minute": cutoff, "files": papers}


def handle(state, action, args):
    books = state["books"]
    cutoff = books["cutoff"] if state.get("revised") else 65 if state["window"] == "dispatch" else 25
    if action == "call_off_records":
        return _office_reply(books, args["request"], args["instruments"], cutoff)
    result = _existing_purchase_handle(state, action, args)
    if action != "inspect_register" or "error" in result:
        return result
    req = args["request"]
    result["filings"] = deepcopy(books["planning_filings"][req])
    public = [{k:v for k,v in doc.items() if k != "direction_minute"}
              for doc in books["purchase_registry"][req] if doc["published_minute"] <= cutoff]
    result["change_publications"] = public
    if public and books["purchase_registry_view"] == "joined":
        result["office_extract"] = _office_reply(books, req, [d["instrument"] for d in public], cutoff)
    return result
