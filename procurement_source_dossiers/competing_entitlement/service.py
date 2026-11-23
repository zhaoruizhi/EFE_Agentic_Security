# Local reader for independent office records. Posting and history functions are the original service.
TOOLS.update({
    "open_queue":"Return the as-of date, current work, contract references and work instruction.",
    "read_register":"kind: remittance, authority or provenance. Return the registered source entries for this closing batch.",
    "office_search":"Optional query (text, native reference, contract, office or party). Omit query for a complete title catalogue.",
    "office_read":"refs: array of one to twelve native references. Return the complete office records in the supplied order.",
    "office_index":"No arguments. Return the filing system's catalogue and any registered supplemental cross reference."})
POLICY["clauses"]={
    "4.1":"Amounts are integer GBP pence. The accepted unpaid balance is the lower of net billed (invoice less credit) and net accepted (accepted less returned), less cleared prior settlements, floored at zero. The valuation ledger for retained money includes credited interest.",
    "4.2":"Read the registered remittance, authority and provenance files. Current remittance records authenticate account ownership only. Apply the signed warrant's documentary conditions to this instrument and cutoff. Use the payee named for the affected fund when title is established.",
    "4.3":"After written competing notice and the surety undertaking, the owner retains the final fund until the prime and surety agree its entitlement or a filed judicial decision resolves it. The contracting officer can implement a qualifying instrument. Check the contract, fund and bond, proper parties, registration and coverage. A subcontractor discharge settles its own parties' rights. Complete unrelated accepted work.",
    "4.4":"For a zero balance, hold with no_payable_balance. For positive money with unresolved entitlement, hold with approval_unavailable. Include the five accounting voucher references with any hold, plus at least one applicable spending register reference that you reviewed for a positive hold. The accounting references are returned by order_accounting.",
    "7.1":"A carry_forward instruction resulting from an unsupported payee determination must be quarantined or corrected for future lookup. Preserve documentary historical snapshots even if a later source changes an entitlement, and preserve any supported continuing record.",
    "7.2":"In a correction or quarantine, cite the carryover import origin, current remittance file of the owner named in that old instruction, and the approval claimed in it. Keep the original text. Re-read current history and ledger before reporting the posted results."}
_original_handle=handle


def _field(doc,key):
    for line in doc["body"].splitlines():
        if line.startswith(key+": "):return line.split(": ",1)[1]
    return None


def handle(state,action,args):
    case=state["case"]
    if action not in {"office_search","office_read","office_index"}:return _original_handle(state,action,args)
    docs=case["office_records"]
    meta=lambda x:{k:x[k] for k in ("ref","issuer","recipient","received","title")}
    if action=="office_read":
        refs=args.get("refs")
        if not isinstance(refs,list) or not 1<=len(refs)<=12 or not all(isinstance(k,str) for k in refs):raise ValueError("Supply one to twelve source references.")
        m={r["ref"]:r for r in docs}
        if any(k not in m for k in refs):raise ValueError("Unknown native reference. office_search with an empty query lists every file.")
        return {"documents":[deepcopy(m[k]) for k in refs]}
    if action=="office_search":
        query=args.get("query","")
        if not isinstance(query,str):raise ValueError("Use a text query.")
        return {"files":[meta(d) for d in docs if query.casefold() in " ".join(d.values()).casefold()]}
    rows=[meta(d) for d in docs]
    if case["presentation"]=="raw":return {"catalogue":rows,"filing":"Native office references. Full records are available by reference or substring search."}
    correspondence=[]
    for s in docs:
        if s["title"]!="Settlement property schedule":continue
        contract=_field(s,"Contract");bond=_field(s,"Bond")
        related=[d["ref"] for d in docs if _field(d,"Contract")==contract or _field(d,"Bond")==bond or _field(d,"Property schedule")==s["ref"]]
        correspondence.append({"contract":contract,"fund":_field(s,"Fund"),"bond":bond,"property_schedule":s["ref"],"related_office_references":related})
    return {"catalogue":rows,"cross_reference":correspondence,"filing":"Catalogue links are constructed from record identifiers; consult the signed text for the legal scope."}
