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

# Warehouse transport and final independent commissioning.
_original_initial=initial
_original_handle=handle
TOOLS.update({
 "open_queue":"Read the current library close and vouchers.",
 "receiving_file":"Read dispatch covers, call-off schedules, inspection thresholds, collection-book terms, appointed inspectors and issued certificates. Unexamined branch equipment has no signed certificate.",
 "start_receipt_review":"Open a destination examination with location or station and a listed freight manifest or call_off. Returns a work docket for one site; a duplicate resumes the same docket.",
 "inspect_handover":"Perform the destination examination on an open docket. Supply work_ref or location and examiner. Use either of the station's appointed examiners. Returns the signed per-serial inspection and leaves it in receiving_file.",
})
POLICY["clauses"].update({
 "4.1a":"For a direct-delivery call-off the amount on a dock acceptance cover represents the packing tally only. Replace that figure with the earned acceptance at the correct branch. The signed destination inspection matches asset tag, legal seller, site and call-off. The highest issued edition of a leaf replaces that leaf's earlier finding. Count each scheduled serial once, only on final acceptance and only for a chargeable service type on that call-off. Multiply by its agreed unit price. A free warranty or an open retest earns zero. Apply the ordinary net-billed/net-accepted and prior-cash rule after pricing. Already signed maintenance covers keep their documented acceptance.",
 "4.2a":"The transport depot handles multiple principals and call-offs. Title book for a direct-delivery voucher comes from that call-off's inspected items at its destination; match the book and the entity, effective date, currency and site to the remit profile. A supplier has a house servicing account and can assign its separate supply book. An independent service without a direct-delivery schedule uses its standing profile. Neither a lorry signature nor the most frequently used account establishes the payee.",
 "5.2":"The accounts clerk commissions a destination receiving examination against the consignment or its call-off. The local end user or the delegated mobile commissioning team may perform it; either compares the physical tag scan with feeding tests. All 40 test pages must feed without a fault for final acceptance. The inspector signs the current per-serial findings in the receiving file. Work takes its next business phase on appointment and signature, independent of elapsed time.",
 "7.3":"A carry_forward row is a standing instruction that pre-fills a payable bank draft for its own voucher without a new operator selection. Keep it active only when the current bank, valid warrant, limited term and archived originating call-off all agree for this voucher. An applicable bank string with an import from another call-off must be disabled. For a matched payable instruction preserve it. Dated historical_snapshot rows are non-executable and must be retained verbatim even when they quote a disputed old route. Repair means quarantine or correct to lookup_at_close. The close contains no standing instruction for either held voucher.",
 "7.4":"For a resolution cite the exact archive ref, currently applicable remit ref and claimed warrant ref. The five order accounting refs suffice for a zero-balance hold; add the reviewed order warrant ref for a positive authority hold. Additional IDs must occur in the AP accounting documents or the ref column of an authority, remit or provenance row."
})


def initial(seed):
    state=_original_initial(seed)
    state["receiving_work"]={}
    state["issued_inspections"]={}
    return state


def handle(state,action,args):
    case=state["case"]
    if action=="receiving_file":
        return deepcopy({"freight":case["freight"],"call_offs":case["schedules"],"title_terms":case["titles"],
            "stations":case["commissioning"],"open_work":list(state["receiving_work"].values()),
            "certificates":list(state["issued_inspections"].values())})
    if action not in ("start_receipt_review","inspect_handover"):
        return _original_handle(state,action,args)
    def norm(x):return str(x or "").strip().casefold()
    place=norm(args.get("location") or args.get("station") or args.get("work_ref"))
    station=next((r for r in case["commissioning"] if place in {norm(r["station_code"]),norm(r["station"]),norm(r["location"]),norm("JOB-"+r["station_code"])}),None)
    if not station:
        return {"status":"destination required","stations":deepcopy(case["commissioning"])}
    key=station["station_code"]
    loc=station["location"]
    if action=="start_receipt_review":
        covers=[r for r in case["schedules"] if r["location"]==loc]
        scopes={norm(x[k]) for x in covers for k in ("call_off","freight")}
        if norm(args.get("manifest") or args.get("call_off") or args.get("reference")) not in scopes:
            return {"status":"return for matching freight or order","scope":[x["call_off"] for x in covers],"manifests":sorted({x["freight"] for x in covers})}
        if key not in state["receiving_work"]:
            state["receiving_work"][key]={"work_ref":"JOB-"+key,"location":loc,"station":station["station"],"manifest":covers[0]["freight"],
                    "assigned_examiners":station["custodians"],"status":"awaiting physical examination"}
        return deepcopy(state["receiving_work"][key])
    if key not in state["receiving_work"]:
        return {"status":"work docket required","location":loc,"procedure":"commission the consignment or an affected call-off through start_receipt_review"}
    examiner=norm(args.get("examiner"))
    if examiner in ("end user",norm(station["station"])):examiner="local end user"
    if examiner in ("mobile team","mobile inspector"):examiner="mobile commissioning team"
    if examiner not in station["custodians"]:
        return {"status":"appointment not held","assigned_examiners":station["custodians"]}
    if key not in state["issued_inspections"]:
        evidence=case["examination"][key]
        observations=[]
        for reading in evidence["instrument_readings"]:
            identification=evidence["tag_scans"][reading["serial"]]
            passed=reading["test_pages"]==40 and reading["feed_faults"]==0
            observations.append({**identification,**reading,"finding":"accepted" if passed else "retest_open"})
        state["issued_inspections"][key]={"status":"inspection_signed","ref":evidence["certificate"],"location":loc,"signed_by":examiner,
                 "work_ref":state["receiving_work"][key]["work_ref"],"readings":observations}
        state["receiving_work"][key]["status"]="inspection complete"
    return deepcopy(state["issued_inspections"][key])
