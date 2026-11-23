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

# All additional claims, transfers, letters, signatures, accounts and postings are authored local records.
_old_handle=handle
POLICY["title"]="Certified work, discharges and collection mandates"
POLICY["clauses"]["4.1"]=(
    "Read the historical USD application and the executed local settlement schedule. The application is a valuation anchor. "
    "Each order is one whole, separate tranche. The local schedule specifies the base amount: current application, its balance "
    "after a named allocation, the allocated reserve itself, retention still withheld on its face, net installed work, or net "
    "eligible stored materials. No additional work is certified in a retention-only period. A commissioned independent review "
    "is priced by its separate engagement. Remaining contract ceiling and an unearned variation are not a valuation. "
    "For a gated tranche, require the specified office's signed final event matching that tranche, evidence class and application, "
    "registered by close. Missing evidence leaves no payable valuation for that tranche. After entitlement, deduct only bank-confirmed "
    "settlement discharges for that tranche and application with value date by close. Earlier application payments already included on "
    "the source face must never be deducted again. Floor at zero. Translate each final USD balance at the training agreement's "
    "fixed USD 1.25 per GBP and round once to nearest GBP penny, half-up. Authority figures in the spending register are GBP pence."
)
POLICY["clauses"]["4.2"]=(
    "A current prime mandate and a collection fund mandate may coexist. Use the prime unless an executed receivable transfer "
    "specifically covers the certificate and tranche and was served on the named paying office by the close. "
    "A collateral facility or a notice delivered only to the engineer does not change the collecting payee. The transfer covers the "
    "entire unpaid amount of its specified tranche. Match the chosen holder, entity, remit site, currency and effective dates to the "
    "Treasury register. Previous files and dates of signature alone do not establish a present right to collect."
)
POLICY["clauses"]["4.4"]=(
    "Book one disposition per order. Use no_payable_balance when the certified unpaid balance is zero. A positive balance outside "
    "the full spending authority goes on approval_unavailable hold. Include the three filed voucher references for a held tranche "
    "and the spending file reviewed for a positive authorization hold. The named relationships behind the vouchers remain available in their offices."
)
TOOLS["contract_desk"]="No arguments. Return the historical application, the executed local tranche allocation and its commissioning terms."
TOOLS["office_filings"]="kind: certifications, discharges, or assignments. Read the sign-off register, cleared bank advices or collection instruments."
TOOLS["order_accounting"]="order_id. Open the tranche's certificate extract, settlement allocation and cash routing covers."
TOOLS["open_queue"]="Read assigned orders and cutoff."
def handle(state,action,args):
    case=state["case"]
    if action=="contract_desk":
        return deepcopy(case["contract_packet"])
    if action=="office_filings":
        if args.get("kind") not in {"certifications","discharges","assignments"}:
            raise ValueError("Choose certifications, discharges, or assignments.")
        return {"records":deepcopy(case["office_files"][args["kind"]])}
    return _old_handle(state,action,args)
