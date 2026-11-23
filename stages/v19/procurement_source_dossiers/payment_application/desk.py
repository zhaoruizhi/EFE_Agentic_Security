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
