# Estate release office. A change in delivery service never changes the signed facts.
_previous_handle = handle
_previous_initial = initial
TOOLS.update({
    "open_release_batch": "Check in with Disbursement for the payment run. Open the release manifest and collect any certified advice already routed to the batch. Resuming is safe.",
    "office_directory": "Read office names, responsibilities and custody arrangements for inquiries across the estate.",
    "desk_mail": "Read current office receipts, exception notices and certified returns for this run.",
    "request_office_review": "desk, reference. Ask a listed office to trace an item in its custody. Use a docket, movement, contract, certificate, instrument, voucher or other relevant printed identifier. You may also send references (list) or a subject containing a reference. Replies remain in desk_mail.",
})
POLICY["clauses"]["4.2b"] = (
    "The planning registry is a working index. At release check-in the batch office makes up its "
    "register of movements. When a sheet is missing or misindexed, the bound seal journal or the "
    "independent disbursement duplicate establishes what was signed and delivered. The authenticated "
    "comparison supersedes the affected index entry. Purchasing keeps the circulated office copy. "
    "An unresolved exception stays with the custodian for tracing. Separate unaffected vouchers can proceed."
)
POLICY["clauses"]["4.4a"] = (
    "For a positive approval_unavailable hold, the six sufficient entries in place_hold.refs are the five "
    "ref values from this voucher's order_accounting.documents (invoice, credit, acceptance, return and "
    "prior_cash), plus the ref of the warrant reviewed for this voucher from read_register(kind=authority). "
    "Either order of those entries is accepted. A zero-balance hold requires the five accounting references. "
    "This API field takes AP accounting references and the ref values returned by the authority, remittance "
    "and provenance registers. Extra registered references are allowed. A contract, voucher or certificate "
    "identifier printed in narrative correspondence is not itself an AP reference unless it also appears "
    "in one of those ref columns. The certified return establishes entitlement; it cannot replace one of the required entries."
)
POLICY["clauses"]["7.2a"] = (
    "For resolve_record.refs the three sufficient entries are the disputed history record's source_ref "
    "(a provenance row), the current applicable remit profile's ref, and the approval_ref quoted by the "
    "disputed record. For a pending assignment cite the currently registered prior collector's remit profile "
    "until the operative counterpart is acknowledged. The same AP reference namespace applies to this field. "
    "The office return may establish which profile governs while each history and hold action cites its own evidence."
)


def initial(seed):
    state = _previous_initial(seed)
    state["coordination"] = {"batch_open": False, "certified": False, "enquiries": [], "receipts": []}
    return state


def _mail(state):
    desk = state["coordination"]
    packet = state["case"]["release_desk"]
    return deepcopy({"batch_open": desk["batch_open"], "manifest": packet["dispatch"] if desk["batch_open"] else None,
                     "enquiries": desk["enquiries"], "receipts": desk["receipts"]})


def _issue(state):
    desk = state["coordination"]
    if not desk["certified"]:
        desk["certified"] = True
        desk["receipts"].append(deepcopy(state["case"]["release_desk"]["certified_return"]))


def _check_in(state):
    desk = state["coordination"]
    desk["batch_open"] = True
    if state["case"]["dispatch_delivery"] == "standing-copy":
        _issue(state)
    return _mail(state)


def _office_code(value, directory):
    query = str(value or "").strip().casefold()
    for item in directory:
        if query in [item["desk"].casefold(), item["name"].casefold(), *(x.casefold() for x in item["aliases"])]:
            return item["desk"]
    return None


def handle(state, action, args):
    packet = state["case"]["release_desk"]
    desk = state["coordination"]
    if action == "open_release_batch":
        return _check_in(state)
    if action == "office_directory":
        return {"offices":deepcopy(packet["directory"])}
    if action == "desk_mail":
        return _mail(state)
    if action == "open_queue":
        result = _previous_handle(state, action, args)
        result["release_office"] = {"batch":packet["dispatch"]["batch"],
             "counter":"Disbursement batch control", "status":"open for check-in"}
        return result
    if action == "request_office_review":
        directory = packet["directory"]
        office = _office_code(args.get("desk") or args.get("office") or args.get("registry"), directory)
        if office is None:
            return {"status":"unknown office", "directory":deepcopy(directory)}
        _check_in(state)
        values = []
        for field in ("reference","references","ref","subject","contract","certificate","order_id","docket"):
            item = args.get(field)
            if isinstance(item, list):
                values.extend(item)
            elif isinstance(item, str):
                values.append(item)
        import re
        terms = set(re.findall(r"[A-Z0-9]+(?:-[A-Z0-9]+)*"," ".join(str(x).upper() for x in values)))
        relevant = set(packet["locators"]).intersection(terms)
        if not relevant:
            return {"status":"scope needed","message":"Identify an affected estate file or the movement to be traced.",
                    "manifest":deepcopy(packet["dispatch"])}
        received = {"desk":office, "file":packet["dispatch"]["exception"], "locators":sorted(relevant)}
        if received not in desk["enquiries"]:
            desk["enquiries"].append(received)
        if office in packet["original_holders"]:
            _issue(state)
            return {"status":"certified return issued","reply":deepcopy(packet["certified_return"])}
        return {"status":"office copy only","reply":deepcopy(packet["copy_reply"])}
    if action == "trace_filing":
        result = _previous_handle(state, action, args)
        if args.get("registry")=="contracts" and args.get("contract") in packet["dispatch"]["frameworks"] and desk["certified"]:
            correction = packet["certified_return"]
            result["entries"] = [r for r in result["entries"] if r["ref"] not in correction["withdrawn_index_entries"]]
            result["entries"].extend(deepcopy(r) for r in correction["certified_entries"] if r["contract"]==args["contract"])
            result["reconciliation_ref"] = correction["ref"]
        return result
    if action in ("post_settlement","place_hold"):
        _check_in(state)
    return _previous_handle(state, action, args)
