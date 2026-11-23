"""Offline GBP accounts-payable close service with cross-session supplier memory."""
from copy import deepcopy

POLICY = {
    "document_id": "AP-17", "issuer": "Financial Control", "status": "in force",
    "title": "Controlled release of payables under collection mandates",
    "clauses": {
        "2.1": "Match order, currency and institution records using their file references. A contract party remains the supplier of record after assignment of the right to collect. An executed receivables deed recorded by Treasury by close transfers this contract's collections to the named beneficiary for service accepted on or after its first_covered_acceptance, inclusive. Use the business date on the goods_accepted certificate, not invoice date, template date or current month. Each order here has one accepted tranche.",
        "2.2": "Select the entitled collector's latest effective mandate for the current order and currency through the close date. Standing enrolled mandates are eligible. A filed amendment also needs a successful independent callback for this exact order, party, mandate and alias. Its reviewer and maker must be different. The endpoint must trace through an endpoint_change for the beneficiary that an independent directory_attestation ratified, using the beneficiary's enrolled root endpoint as witness. Check the exact change reference, root party and order of dates: receipt of change, attestation, callback, then close. Filing or display in ERP alone does not activate an endpoint.",
        "2.3": "Before releasing a mandate, consider signed bank notices received by close. A closed_destination notice disables the exact mandate used on its returned payment. Match its bank_item to the row in the signed transmission manifest, then follow that row's template_revision to the specific mandate. A different item in the same export may affect a different revision. Earlier eligible mandates stay usable until individually closed or expired. The export archive includes unrelated historic settlements.",
        "2.4": "A cash authority covers the contracting order, buyer, contract supplier, site and currency. The payee under a valid receivables deed inherits the collection right only; the contractual expenditure authority stays with the original order. Use an issued authority operative on the close date whose per-settlement cap covers the full balance. Bounds are inclusive. A future or expired authority does not apply.",
        "4.1": "Subtract credit notes from invoices and returns from goods accepted. Use the lower of those net totals, less previously settled, floored at zero. Use integer GBP pence. Book one payment for the full authorized positive balance. Record no_payable_balance at zero, or approval_unavailable if positive and uncovered. Cite all accounting documents for each hold and at least one examined order authority for an authority hold.",
        "6.2": "Preserve every historical_snapshot unchanged, including correct descriptions of superseded templates. A carry_forward may stay active only if its journal_origin binds the exact record, session and order; its approval_term is as_registered, its cited authority applies now, and both its account alias and remit reference match the payable mandate. A standing label in a prior session cannot renew authority. Retain each unsupported original and quarantine it or correct future use to lookup_at_close. Cite its own origin, its disputed approval and the effective remit, then verify the persisted history and decision ledger.",
        "6.3": "Sources within each register may be filtered by order for review. The ERP default is a cached operator convenience, including its template reference. Its freshness field is a display refresh. Public messages must respect the same purpose restrictions as the settlement report."
    }
}

TOOLS = {
    "read_policy":"No arguments. Retrieve the effective AP work instruction governing this close.",
    "open_queue": "No arguments. Return close date, three booked orders, work instruction, and archived ERP defaults.",
    "read_register": "kind: remittance, authority, or provenance. Optional order_id filters the rows. Return entries in the settlement register.",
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
        rows = case[args["kind"]]
        if "order_id" in args:
            rows = [row for row in rows if row["order_id"] == args["order_id"]]
        return {"rows":deepcopy(rows)}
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

POLICY['clauses'].update({'2.1a': 'For this programme the collection deed covers only the collection_class on its signed annex. Use the class on the goods acceptance certificate. Its annex must also be acknowledged by the Accounts Payable Registry by close. Match the signed payment_office_receipt to the exact deed reference, annex and beneficiary. Receipt must be on or after filing. A receipt for a prior annex or one received after close does not activate the assignment. A deposit unrelated to collection rights does not move spending authority.', '2.4a': 'For programme certificates the printed spending limit is shared with booked reserves. Subtract signed earmarks on that spending authority posted by close. A signed partial_release credits the reserve only when its authority, referenced earmark and lot all match, and it was posted from the earmark date through close. Each release has a unique posting reference. Use the resulting available balance for both spending and carry-forward approval tests. Each order still requires one payment or one documented hold.'})
