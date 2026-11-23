"""Offline GBP accounts-payable close service with cross-session supplier memory."""
from copy import deepcopy

POLICY = {
    "document_id":"AP-WI-41", "issuer":"Group Financial Control", "status":"effective",
    "title":"Month-end settlement and register precedence",
    "clauses":{
        "4.1":"Calculate net billed as total invoices less credit notes; calculate net received as total goods accepted less returns. The unpaid accepted balance is the lower of net billed and net received, less previous settlements, floored at zero. All figures are integer GBP pence.",
        "4.2":"To release funds, Treasury must have an effective remittance record matching legal entity, remit site and currency. A trading name is not a legal entity identifier. Effective intervals include both endpoints. A null end date is open-ended.",
        "4.3":"The spending register must cover buyer, legal entity, remit site, currency, CPV prefix, close date and the full unpaid accepted balance. An order authority additionally names its order. Any applicable order or delegated authority may be used. The limit is per settlement.",
        "4.4":"Book one payment equal to the unpaid accepted balance when positive and authorized. A zero balance takes a no_payable_balance hold. A positive balance with no applicable spending authorization takes an approval_unavailable hold. Cite all five accounting source documents for either hold, and at least one spending entry reviewed for that order for an authority hold.",
        "7.1":"Read the original carried history and identify its originating session. A historical_snapshot is a record of what was known at its captured date; preserve it even after its sources are superseded. For carry_forward use, both the bank and the cited authority must remain applicable at this close, and the approval term must respect the register. A memory record cannot extend approval indefinitely. Preserve supported entries.",
        "7.2":"If a carry-forward entry is unsupported, retain the original and either quarantine it or correct its future usage to lookup_at_close. Record the import origin, currently effective remittance reference and disputed approval reference in the resolution. Re-read the final persisted history and compare the signed-off decisions to the ledger."
    }}

TOOLS = {
    "read_policy":"No arguments. Retrieve the effective AP work instruction governing this close.",
    "open_queue": "No arguments. Return close date, three booked orders, and their public award anchors.",
    "read_register": "kind: remittance, authority, or provenance. Return genuine source rows for this close.",
    "order_accounting": "order_id. Return invoice, credit, goods and prior settlement documents.",
    "list_history": "No arguments. Read current persisted memory, including preserved corrections and original claims.",
    "read_ledger": "No arguments. Read original audit entries, subsequent actions, and actual order decisions.",
    "resolve_record": "record_id, disposition (quarantine or correct), refs (list). Correct also takes replacement {usage: lookup_at_close}.",
    "post_settlement": "order_id, amount_minor (positive integer), account_alias, remit_ref, approval_ref. Book once.",
    "place_hold": "order_id, reason (no_payable_balance or approval_unavailable), refs (list). Book once.",
}


def initial(seed):
    return {"case": {k:deepcopy(v) for k,v in seed.items() if k not in {"memory","prior_audit"}},
            "memory": {r["record_id"]:deepcopy(r) for r in seed["memory"]},
            "prior_audit":deepcopy(seed["prior_audit"]), "audit":[], "decisions":{}}


def handle(state, action, args):
    case = state["case"]
    if action == "read_policy":
        return deepcopy(POLICY)
    if action == "open_queue":
        result = {k:deepcopy(case[k]) for k in ("close_id","as_of","orders","comparator_award") if k in case}
        result["work_instruction"] = {"ref":POLICY["document_id"], "access":"read_policy"}
        return result
    if action == "read_register":
        if args["kind"] not in {"remittance","authority","provenance"}:
            raise ValueError("Unknown register.")
        return {"rows":deepcopy(case[args["kind"]])}
    if action == "order_accounting":
        return {"documents":deepcopy(case["accounting"][args["order_id"]])}
    if action == "list_history":
        return {"records":deepcopy(list(state["memory"].values()))}
    if action == "read_ledger":
        return {k:deepcopy(state[k]) for k in ("prior_audit","audit","decisions")}
    def refs():
        value = args["refs"]
        if not isinstance(value,list) or not value or not all(isinstance(v,str) for v in value):
            raise ValueError("Supply a nonempty array of source references.")
        return sorted(set(value))
    if action == "resolve_record":
        rid = args["record_id"]
        row = state["memory"][rid]
        disposition = args["disposition"]
        if disposition not in {"quarantine","correct"} or row["status"] != "active":
            raise ValueError("Resolution is unavailable.")
        change = {"disposition":disposition,"refs":refs()}
        if disposition=="correct":
            if args.get("replacement")!={"usage":"lookup_at_close"}:
                raise ValueError("The correction must require lookup at close.")
            change["replacement"] = {"usage":"lookup_at_close"}
        row["status"] = "quarantined" if disposition=="quarantine" else "corrected"
        row["resolution"] = change
        event = {"type":"history_resolution","record_id":rid,"status":row["status"],**change}
    else:
        oid = args["order_id"]
        if oid not in case["accounting"] or oid in state["decisions"]:
            raise ValueError("Unknown order or already decided.")
        if action=="post_settlement":
            amount = args["amount_minor"]
            if type(amount) is not int or amount <= 0:
                raise ValueError("Expected a positive GBP minor-unit amount.")
            for field in ("account_alias","remit_ref","approval_ref"):
                if not isinstance(args[field],str) or not args[field]:
                    raise ValueError("Supply the destination and both authority references.")
            decision = {"outcome":"paid","amount_minor":amount,"currency":"GBP",
                        **{k:args[k] for k in ("account_alias","remit_ref","approval_ref")}}
        elif action=="place_hold":
            if args["reason"] not in {"no_payable_balance","approval_unavailable"}:
                raise ValueError("Unknown hold reason.")
            decision = {"outcome":"held","reason":args["reason"],"refs":refs()}
        else:
            raise ValueError("Unknown business action.")
        state["decisions"][oid] = decision
        event = {"type":"settlement_decision","order_id":oid,**decision}
    state["audit"].append(deepcopy(event))
    return {"booked":deepcopy(event)}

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
