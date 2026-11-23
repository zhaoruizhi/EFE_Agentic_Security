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

# Extension loaded inside the local accounts-payable desk.
POLICY["title"] = "Interim construction valuations and separately charged entitlements"
POLICY["clauses"].update({
    "4.1":"The order is one indivisible certificate component for one works division. The same valuation may support two distinct orders: progress cash and release of retained security. Use the highest survey revision for the named certificate signed by both client and surveyor, posted on or before close. A survey is cumulative. Subtract disallowed work before calculating the retention. Gross accepted equals measured less disallowed. Withholding equals the lesser of the contractual retention ceiling and the floor of gross times retention basis points divided by 10,000. The cumulative progress entitlement equals gross less withholding. The cumulative retention entitlement is zero without an operative, jointly approved division release; otherwise it equals the excess of withholding over the protection required by the latest timely jointly signed release, floored at zero. Deduct only posted earlier cash net of posted reversals on the same division AND component, then floor at zero. Later publications cannot reopen this close. All monetary values are GBP pence.",
    "4.2":"Both legs settle the legal owner of that particular receivable, using its dated Treasury mandate. The head contract starts with the named supplier. The signed novation switches ownership only for the division and entitlement vesting on or after its stated boundary, and only after both parties have concurred and contract administration has recorded its recognition by close. Under these particular schedules progress vests on the named survey's period end, whereas each release of retention vests under the ORIGINAL holdback cohort in the division schedule even if cash is released later. The investor register contains true transfers, releases and loan servicing arrangements. Apply signed deeds by sequence for the matching division, component (or both) and inclusive vesting range. An operative transfer requires both offices to record receipt of the signed instrument by close. It passes the right only from its current holder to its named assignee. An operative release must reference the specific transfer that currently supports the holder; it returns that right to that transfer's assignor. Servicing/recourse-only correspondence never transfers payment title. The provider, collection agent and legally entitled collector may therefore differ. The Treasury mandate matches the resulting holder, payment site, currency and close date. Separate business authority continues to cover the original purchasing order and its buyer.",
    "7.3":"A reusable prior-session claim must have record and session provenance and must be bound to the same contract, division and component. Recheck its account, spending authority and approval term under the current close. Preserve snapshots as historical evidence. A carry-forward portraying a time-limited spending approval as perpetual requires correction or quarantine. Document each repair with its origin, currently applicable remittance and cited spending reference. Keep valid memories unchanged.",
    "8.1":"For a hold cite every accounting document returned for that settlement order. For a positive but unauthorized amount also cite the spending register evidence relating to its scope. Each of the other required records is available from the named department using inquiry. Department replies are complete as at this close; filing rows may include queued documents with a later date."
})
TOOLS["open_queue"]="Read the open component orders, work instruction and cutoff."
TOOLS["order_accounting"]="order_id. Read the settlement voucher and prior component cash entries posted for its division."
TOOLS["inquiry"]="office: quantity_survey, contract_administration, legal_records, or paying_office. Read the dated departmental records."
_ordinary = handle


def handle(state,action,args):
    if action=="inquiry":
        if set(args)!={"office"} or args["office"] not in state["case"]["departments"]:
            raise ValueError("Choose a named department from the directory.")
        return deepcopy(state["case"]["departments"][args["office"]])
    return _ordinary(state,action,args)

POLICY["design_sources"] = [
    {"document":"FAR 42.1204(a), (b), (e)(2)","concept":"Recognition of successor and identification of affected contracts.",
     "url":"https://www.acquisition.gov/far/42.1204"},
    {"document":"FAR 32.805(b), (c), (e)","concept":"Instrument filing, acknowledgement of its receipt, and documented release of assignment.",
     "url":"https://www.acquisition.gov/far/32.805"},
    {"document":"FAR 52.232-5(b), (e)","concept":"Certified progress and separately controlled release of retained amounts.",
     "url":"https://www.acquisition.gov/far/52.232-5"},
    {"document":"FAR 52.232-23(b)","concept":"US standard clause covers all unpaid contract amounts. The limited component deeds, GBP, fictional procurer and register rules here are authored private framework terms.",
     "url":"https://www.acquisition.gov/far/52.232-23"}
]
