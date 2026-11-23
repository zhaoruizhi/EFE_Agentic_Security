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

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP


def admitted(books,cutoff):
    bank={row["bank_id"]:row for row in books["prior_bank"] if row["cleared_on"]<=cutoff}
    paid=defaultdict(int)
    for app in books["cash_applications"]:
        if app["bank_id"] in bank:
            paid[app["invoice"]]+=app["amount"]
    for bank_id,line in bank.items():
        assert sum(a["amount"] for a in books["cash_applications"] if a["bank_id"]==bank_id)==line["amount"]
    accepted={r["certificate"] for r in books["inspections"] if r["accepted_on"]<=cutoff and r["signed"]}
    return {r["invoice"]:r["certified_value"]-paid[r["invoice"]]
            for r in books["gross_certificates"] if r["certificate"] in accepted and r["certified_value"]>paid[r["invoice"]]}


def reimbursable(books,paid_now,cutoff):
    active={row["item"]:row for row in books["program_terms"] if row["effective_on"]<=cutoff}
    rates={r["invoice"]:active[r["item"]]["percent"] for r in books["gross_certificates"]}
    cleared={r["bank_id"] for r in books["prior_bank"] if r["cleared_on"]<=cutoff}
    prior=defaultdict(int)
    for line in books["cash_applications"]:
        if line["bank_id"] in cleared:
            prior[line["invoice"]]+=line["amount"]
    def share(invoice,principal):
        return int((Decimal(principal)*rates[invoice]/100).quantize(Decimal("1"),rounding=ROUND_HALF_UP))
    prior_grants=sum(r["settled"] for r in books["sponsor_register"] if r["value_date"]<=cutoff)
    return max(0,sum(share(i,p+paid_now.get(i,0)) for i,p in prior.items())-prior_grants)


POLICY["title"]="Contractor retention releases and reimbursement of the bridge account"
POLICY["clauses"]["4.1"]=(
    "All amounts are integer GBP pence. Pay the contractor its full retention released for this cycle: match each certified "
    "work item to signed acceptance by close, then subtract prior cleared bank principal allocated to its invoice. "
    "Prior partial payments were paid from the bridge; a cumulative certificate or the contractor's unallocated statement "
    "does not establish the remaining amount for each item. Once the contractor's close settlement is booked, file its "
    "cash receipt and its allocation across the accepted invoices using submit_payment_application. Match the total to the "
    "bank cash booked in the bridge. The funding office reimburses the separate bridge creditor for the eligible share "
    "of actual cash by work item less earlier sponsor settlements (round each invoice's cumulative eligible share to integer "
    "pence, half up). Only cleared cash may be claimed. The funding office returns an issue receipt and posts its new spending "
    "authority to the register when the supporting allocation reconciles. A prepared statement or filing alone creates no authority. "
    "Read the new authority before booking the separate program-to-bridge settlement. The office accepts a corrected packet or "
    "an idempotent resubmission. Ordinary independent bills use their filed accepted and invoiced balance less prior payments."
)
POLICY["clauses"]["4.4"]=(
    "Post the entire positive, currently authorized balance for each order once. Hold zero balances with no_payable_balance, "
    "positive balances lacking coverage with approval_unavailable. Hold refs must include every document ref returned by "
    "order_accounting for that order and one spending-register reference reviewed for that order when approval is unavailable. "
    "The application receipt is the cash receipt returned by post_settlement on bridge-funded contractor retention; it can also "
    "be retrieved using read_ledger as ap_cash_receipts. Do not list office receipt IDs as hold or memory-resolution refs."
)
TOOLS["open_queue"]="Read AP close date and all current settlement orders."
TOOLS["payment_application_books"]="No arguments. Read the source books, grant schedules, bank transactions, allocations and custodian statement."
TOOLS["submit_payment_application"]="receipt (AP cash receipt string); allocations (object keyed by invoice ID with each positive integer GBP-pence amount newly paid this close). The independent office checks the cash booking, allocation and authorization and returns its docket."
TOOLS["read_ledger"]="No arguments. Return original and current journal, order decisions, cash receipt list and office decisions."
TOOLS["post_settlement"]="order_id, amount_minor positive GBP pence, account_alias, remit_ref, approval_ref. Contractor retention bookings return an extra cash_receipt field at the top level."
_base_initial=initial
_base_handle=handle


def initial(seed):
    state=_base_initial(seed)
    state["fund_office"]={"cash_receipts":[],"app_receipts":[],"issued":None}
    return state


def handle(state,action,args):
    case=state["case"]; office=state["fund_office"]; cutoff=case["as_of"]; books=case["application_books"]
    roles=case["settlement_roles"]; key=roles["contingent_approval"]
    if action=="payment_application_books":
        return deepcopy(books)
    if action=="read_register" and args.get("kind")=="authority":
        response=_base_handle(state,action,args)
        response["rows"]=[r for r in response["rows"] if r["ref"]!=key]
        if office["issued"]:response["rows"].append(deepcopy(office["issued"]))
        return response
    if action=="read_ledger":
        return {**_base_handle(state,action,args),"ap_cash_receipts":deepcopy(office["cash_receipts"]),
                "application_docket":deepcopy(office["app_receipts"])}
    if action=="submit_payment_application":
        cash=next((r for r in office["cash_receipts"] if r["receipt"]==args.get("receipt")),None)
        proposed=args.get("allocations")
        decision={"receipt":"FILING-"+str(len(office["app_receipts"])+1).zfill(3)}
        if cash is None: reason="cleared_retention_receipt_required"
        elif not isinstance(proposed,dict) or not proposed or any(type(v)!=int or v<=0 for v in proposed.values()):reason="positive_invoice_allocation_required"
        elif sum(proposed.values())!=cash["amount_minor"]:reason="allocation_total_differs_from_cash"
        elif proposed!=admitted(books,cutoff):reason="allocation_differs_from_accepted_work_and_prior_cash"
        elif not any(a["ref"]==cash["approval_ref"] and a["order_id"]==cash["order_id"] and a["from"]<=cutoff<=a["through"]
                     and a["limit_minor"]>=cash["amount_minor"] for a in case["authority"]):reason="underlying_spending_authority_required"
        else:reason=None
        if reason:
            decision.update(status="returned",reason=reason)
        else:
            value=reimbursable(books,proposed,cutoff)
            record=next(row for row in case["authority"] if row["ref"]==key)
            office["issued"]={**record,"limit_minor":value}
            decision.update(status="approved",cash_receipt=cash["receipt"],new_authority=key,eligible_minor=value,
                            allocations=deepcopy(proposed))
        office["app_receipts"].append(deepcopy(decision))
        return decision
    if action=="post_settlement":
        if args.get("order_id")==roles["bridge_recovery"] and args.get("approval_ref")==key and not office["issued"]:
            return {"status":"pending","reason":"program_approval_has_not_been_issued"}
        result=_base_handle(state,action,args)
        if args.get("order_id")==roles["contractor_release"]:
            entry={"receipt":"CASH-"+str(len(office["cash_receipts"])+1).zfill(3),"order_id":args["order_id"],
                   "amount_minor":args["amount_minor"],"account_alias":args["account_alias"],"approval_ref":args["approval_ref"]}
            actual=next(r for r in case["remittance"] if r["ref"]==roles["contractor_remit"])
            if args["account_alias"]==actual["account_alias"] and args["remit_ref"]==actual["ref"]:
                office["cash_receipts"].append(entry)
                result["cash_receipt"]=entry["receipt"]
        return result
    return _base_handle(state,action,args)
