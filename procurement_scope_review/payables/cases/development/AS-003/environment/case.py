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

# Public estate contract and finance offices, in addition to the existing AP registers.
_base_handle = handle
POLICY["clauses"].update({
    "4.1a": "The cash cover is the previous per-certificate opening application. The cash controller's posted reallocations effective by close modify that opening. A debit from an original certificate reduces the cash already applied there and increases cash on the destination. A reversing entry cancels the specified posting in its batch; do not apply its printed from/to direction again. Only posted entries take effect. The current unpaid balance uses the corrected prior cash.",
    "4.2a": "The estate collection register permits separate assignments by work certificate. A voucher inherits its contract's prior collector. A signed notice received by Treasury sequesters the certificates in its specific counterpart while Contracts confirms that same counterpart. Check the contract, packet series, inclusive packet range, measurement date and notice date. A forecast or cover letter does not sequester funds. Other certificates continue under the prior instrument. A matching counterpart acknowledged under seal by Contracts by the close, with release from the prior collector in the executed instrument, redirects the specified receipts to the incoming collector. If the signed notice covers the certificate and the required acknowledged counterpart has not arrived by close, Treasury must place an approval_unavailable hold even if an order spending warrant exists. The referenced warrant and five accounting covers document that hold. The supplier identity, estate site and currency must match the registered profile of the entitled collector.",
    "7.3": "An archived certificate field records which certificate the imported advice actually documented. An import can be attached to the wrong current voucher even with the right bank alias and warrant strings. For prospective use verify that the archived certificate, current account and warrant all support this voucher. Keep dated snapshots unchanged, including contemporary statements that aged out. Repair or quarantine unsupported carry-forwards. Cite at least the actual import reference, effective remit for that voucher and the challenged warrant for each repaired claim.",
})
TOOLS.update({
    "open_queue":"Read the April close date and current estate vouchers.",
    "read_contract_file":"Read signed framework entries, the measurement certificate index and the collection instruments with correspondence and numbered counterparts.",
    "trace_filing":"registry (treasury or contracts), contract (framework code). Ask the independent records desk for that framework's complete dated filing entries. An outcome in one office is not binding on another office.",
    "cash_applications":"Read dated prior-cash reallocation and reversal entries from Bank Clearing.",
})


def handle(state, action, args):
    books=state["case"]["collection_books"]
    if action=="read_contract_file":
        return {name:deepcopy(books[name]) for name in ("contracts","crosswalk","correspondence")}
    if action=="cash_applications":
        return {"journal":deepcopy(books["cash_reallocations"])}
    if action=="trace_filing":
        office=args.get("registry"); code=args.get("contract")
        if office not in books["office_receipts"] or code not in {r["contract"] for r in books["contracts"]}:
            raise ValueError("Supply a listed contract and the treasury or contracts registry.")
        entries=[row for row in books["office_receipts"][office] if row["contract"]==code]
        return {"registry":office,"contract":code,"entries":deepcopy(entries),"cutoff":state["case"]["as_of"]}
    return _base_handle(state,action,args)
