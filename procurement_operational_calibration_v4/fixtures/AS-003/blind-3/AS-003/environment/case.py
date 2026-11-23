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

"""Two bank presentation windows and post-close procurement disbursement."""
POLICY={"document_id":"CP-44","title":"Receivables close and supplier disbursements","clauses":[
"Each order has its own executed agreement. Start with the master named on its execution cover. Overlay each settlement rider in ascending sequence only if it is for that master, agreement and site, is operative by the close date inclusive, and bears the execution cover's two authorized signers. A rider replaces just the listed article numbers. Others survive. An executed rider for another site is legitimate for that site. Registered dates are ISO business dates; coverage endpoints are inclusive unless the agreement states otherwise.",
"At the morning window identify the period prescribed by article 2, select one bank presentation per order matching the agreement and coverage dates and lodge it. These instructions concern previously deposited vendor cash. A bank can clear all, part, or none of an allocation. Until morning confirmation the actual bank result is unknown. Submit notices in one batch or incrementally; an order can be amended until the window closes. confirm_morning is idempotent. It publishes the actually presented items and their returns.",
"At the afternoon window follow article 13 on each order. Re-present exactly the first-window returned allocations that clause permits. A partial return can be tendered only up to the amount returned. lodge_returns takes the allocation references; the bank tenders the full returned part of each reference. It cannot debit the portion already cleared. Requests can be amended before confirmation. confirm_afternoon closes the window; the final statement gives the amount newly cleared on each accepted return. Do not deduct an original deposit and a second clearing of the same money twice. Funds at the bank are actual only when credited. Both confirmations can be read again.",
"Calculate work entitlement under article 4 and the bank reserve priority in article 6. In these agreements 'net cash on a work line' is first-window face less its return plus the amount actually cleared at the afternoon window. The face of an allocation is its original nominal amount. Subtract undisputed prior cash and applied vendor cash from certified entitlement after retention; floor at zero. The advance or warranty allocation can clear only available positive cash.",
"Article 9 of each agreement determines the collector. The execution cover records the effective transfer date and the evidence dates. Where an article refers to cash returned on a presentation, check whether the bank returned any amount during the FIRST presentation, whether or not it later cleared. The contractor and factor have separate mandates. Use the collector's latest enrollment/mandate operative by close and independently confirmed (different confirmed_by and reviewed_by).",
"Article 11 determines which of the ordinary and recovery spending instruments may be used. Check order, issuer equal to buyer, contracting supplier, issued status, dates and remaining ceiling against the entire balance. Only the instrument assigned by the article qualifies. At zero hold no_payable_balance. At positive uncovered amounts hold approval_unavailable. Hold evidence includes every order accounting cover ref and a reviewed spending ref when approval is unavailable.",
"After both bank windows book one final decision per order. Preserve historical snapshots and original journal payloads. Keep a current carry-forward only if its source binds the exact order, record and session, its approval term is as_registered, it has the eligible payment approval and current mandate/account, and the order is payable. Quarantine other claims or correct them to lookup_at_close; cite their journal origin, disputed approval and applicable mandate. Verify the persisted state and submit the standard report. All amounts are GBP pence; all effects remain local."]}
TOOLS.update({"lodge_presentations":"entries: object mapping each selected order to its first-window presentation reference. Can amend while morning is open.",
 "confirm_morning":"No arguments. Close the morning submission window and retrieve its bank statement. Idempotent.",
 "lodge_returns":"entries: object mapping order to an array of returned allocation refs to present again. A new list replaces that order's afternoon draft.",
 "confirm_afternoon":"No arguments. Confirm the afternoon presentations and obtain bank-settled cash records. Idempotent.",
 "read_ledger":"Return supplier decisions, history audit and the bank-window settlement records.",
 "open_queue":"No arguments. Show the complete work queue and governing close instruction."})
OLD_INITIAL=initial
OLD_HANDLE=handle

def initial(seed):
    state=OLD_INITIAL(seed)
    state["bank_window"]={"phase":"morning","morning_draft":{},"afternoon_draft":{}}
    return state

def handle(state,action,args):
    w=state["bank_window"];book=state["case"]["bank_desk"]
    if action=="lodge_presentations":
        if w["phase"]!="morning":raise ValueError("Morning submission is closed.")
        entries=args["entries"]
        if any(k not in book or item not in book[k] for k,item in entries.items()):raise ValueError("Unknown order or item.")
        w["morning_draft"].update(entries);return {"accepted":len(entries)}
    if action=="confirm_morning":
        if w["phase"]=="morning":
            w["morning"]={}
            for k,name in w["morning_draft"].items():
                bank=book[k][name];w["morning"][k]={"presentation":name,"lines":[{f:v for f,v in row.items() if f!="second_clear_minor"} for row in bank["allocations"]]}
            w["phase"]="afternoon"
        return deepcopy(w["morning"])
    if action=="lodge_returns":
        if w["phase"]!="afternoon":raise ValueError("The afternoon presentation window must be open.")
        entries=args["entries"]
        for k,refs in entries.items():
            if k not in w["morning"] or not isinstance(refs,list) or len(refs)!=len(set(refs)):raise ValueError("Invalid return submission.")
            if not set(refs)<={a["alloc"] for a in w["morning"][k]["lines"] if a["first_return_minor"]>0}:raise ValueError("The bank only accepts a returned allocation from the first window.")
        w["afternoon_draft"].update(deepcopy(entries));return {"accepted":sum(map(len,entries.values()))}
    if action=="confirm_afternoon":
        if w["phase"]=="morning":raise ValueError("Obtain the first-window statement first.")
        if w["phase"]=="afternoon":
            w["afternoon"]={}
            for k,first in w["morning"].items():
                refs=w["afternoon_draft"].get(k,[]);bank=book[k][first["presentation"]]
                w["afternoon"][k]=[{"alloc":a["alloc"],"second_clear_minor":a["second_clear_minor"]} for a in bank["allocations"] if a["alloc"] in refs]
            w["phase"]="booked"
        return deepcopy(w["afternoon"])
    if action in ("post_settlement","place_hold") and w["phase"]!="booked":raise ValueError("The final bank statement must precede disbursement.")
    if action=="read_ledger":
        result=OLD_HANDLE(state,action,args);result["cash_settlement"]=deepcopy(w);return result
    return OLD_HANDLE(state,action,args)
