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

"""Public source structures for three independent accounting operations. Amounts are GBP pence."""
from datetime import date


def voucher_value(b, voucher):
    records=sorted((r for r in b["mailroom"] if r["voucher"]==voucher),key=lambda r:r["date"])
    origin=next(r for r in records if r["action"]=="received")
    for r in records:
        if r["action"]=="replacement_received" and any(j["action"]=="returned_for_correction"
                and j["issue"]==r["issue"] and j["date"]<r["date"] for j in records):
            origin=r
    invoice=next(r for r in b["vouchers"] if r["voucher"]==voucher)
    paid=[r for r in b["bank"] if r["voucher"]==voucher and r["status"]=="cleared"]
    day=max(r["date"] for r in paid)
    elapsed=(date.fromisoformat(day)-date.fromisoformat(origin["date"])).days
    allowed=(invoice["gross"]*invoice["discount_bp"]+5000)//10000 if elapsed<=invoice["days"] else 0
    return origin["receipt"],max(0,invoice["gross"]-sum(r["cash"] for r in paid)-allowed)


def fund_values(b):
    costs={r["item"]:r for r in b["completion_work"] if r["contract"]==b["settlement"]["contract"] and r["certified"]}
    eligible=0
    for r in b["settled_costs"]:
        row=costs.get(r["item"])
        if row and r["payor"]==b["settlement"]["completer"] and r["settled"]:
            eligible+=min(r["amount"],row["verified"])
    cash=eligible-sum(i["amount"] for i in b["previous_distributions"] if i["to"]==b["settlement"]["completer"])
    public=sum(x["determined"]-x["extinguished"] for x in b["revenue"] if x["debtor"]==b["settlement"]["contractor"])
    sub=sum(x["cleared"] for x in b["claim_discharges"] if x["payer"]==b["settlement"]["bond_desk"])
    return cash,public,sub


def freight_value(b,job):
    consign=next(r for r in b["consignments"] if r["job"]==job)
    source=next(r for r in b["original_bills"] if r["bill"]==consign["bill"] and r["office_stamp"])
    carrier=source["carrier"]
    for r in b["endorsements"]:
        if r["bill"]==source["bill"] and r["signed_by_shipper"] and r["received"]<=consign["delivered"]:
            carrier=r["new_billing_carrier"]
    contract=next(r for r in b["tariffs"] if r["route"]==source["route"])
    gross=contract["base"]+contract["per_unit"]*consign["units"]
    cleared=sum(r["amount"] for r in b["payer_bank"] if r["bill"]==source["bill"] and r["payee"]==carrier and r["cleared"])
    return carrier,max(0,gross-cleared),source["bill"]

POLICY["clauses"]["4.4"]=(
    "Book each authorized positive payable in full. Hold a zero balance with no_payable_balance, or a positive payable "
    "lacking sufficient spending authorization with approval_unavailable. Cite all order_accounting cover refs, plus "
    "a genuinely reviewed order spending ref for a positive authority hold. Office docket IDs document the office process "
    "separately and do not belong in the hold refs. Preserve valid snapshots. Inspect the actual effective remit for "
    "the creditor proven from the instrument, and obtain the original session source before repairing any standing history."
)
TOOLS["read_contract_file"]="No arguments. All signed and working records, prior bank cash, terms and versions for the current close."
TOOLS["submit_office_review"]="The order_id and settlement_minor plus the typed evidence fields in the work instruction. Returns a recorded decision or a reason for returning the packet. Corrected filing permitted."
TOOLS["open_queue"]="Four current dockets and the applicable Financial Control instructions."
_first=initial
_origin=handle


def initial(seed):
    state=_first(seed);state["office"]={"docket":[],"issued":{},"offset":None}
    return state


def adjudicate(state,oid,args):
    base=state["case"];b=base["contract_file"];key=base["office_roles"][oid];stage=b["mechanism"]
    if stage=="voucher":
        receipt,amount=voucher_value(b,key)
        sufficient=(args.get("start_receipt")==receipt)
    elif stage=="interline":
        payee,amount,bill=freight_value(b,key)
        sufficient=(args.get("bill")==bill and args.get("billing_entity")==payee)
    else:
        x=b["settlement"];completion,offset,bond=fund_values(b)
        if key=="completion":
            amount=min(completion,x["available_after_prior_cash"]);sufficient=args.get("creditor")==x["completer"]
        else:
            prior=next(oid for oid,kind in base["office_roles"].items() if kind=="completion")
            booked=state["decisions"].get(prior,{})
            if (booked.get("outcome")!="paid" or booked["amount_minor"]!=completion
                    or booked.get("account_alias")!=base["receipt_targets"][prior]["account"]
                    or booked.get("approval_ref")!=base["receipt_targets"][prior]["approval"]):
                return None,"certified_completion_cash_receipt_required"
            residual=max(0,x["available_after_prior_cash"]-booked["amount_minor"])
            applied=min(offset,residual); junior=min(bond,residual-applied)
            amount=junior if key=="payment_bond" else max(0,min(b["private_assignment"]["claim"],residual-applied-junior))
            sufficient=(args.get("creditor")== (x["bond_desk"] if key=="payment_bond" else x["assignee"])
                    and args.get("prior_order")==prior and args.get("senior_offset_minor")==applied)
    if not sufficient or type(args.get("settlement_minor"))!=int or args["settlement_minor"]!=amount:
        return None,"evidence_or_balance_does_not_reconcile"
    if stage=="retained_fund" and key!="completion" and state["office"]["offset"] is None:
        state["office"]["offset"]={"contract":b["settlement"]["contract"],"booked_offset_minor":args["senior_offset_minor"],
                                  "prior_order":args["prior_order"]}
    return amount,None


def handle(state,action,args):
    case=state["case"];office=state["office"];roles=case["office_roles"]
    if action=="read_contract_file":return deepcopy(case["contract_file"])
    if action=="read_policy":
        p=deepcopy(POLICY);p["clauses"]["4.1"]=case["specific_policy"];return p
    if action=="read_ledger":
        return {**_origin(state,action,args),"office_docket":deepcopy(office["docket"]),"booked_public_offset":deepcopy(office["offset"])}
    if action=="read_register" and args.get("kind")=="authority":
        r=_origin(state,action,args)
        r["rows"]=[a for a in r["rows"] if a["order_id"] not in roles]
        r["rows"].extend(deepcopy(list(office["issued"].values())))
        return r
    if action=="submit_office_review":
        oid=args.get("order_id")
        if oid not in roles:raise ValueError("Use a current order requiring an independent determination.")
        amount,error=adjudicate(state,oid,args)
        receipt={"receipt":"REVIEW-"+str(len(office["docket"])+1).zfill(3),"order_id":oid}
        if error:
            receipt.update(status="returned",reason=error)
        else:
            receipt.update(status="signed",settlement_minor=amount)
            if amount:
                template=next(a for a in case["authority"] if a["order_id"]==oid)
                office["issued"][oid]={**template,"limit_minor":min(template["limit_minor"],amount)}
                receipt["authority_ref"]=template["ref"]
        office["docket"].append(deepcopy(receipt))
        return receipt
    if action=="post_settlement" and args["order_id"] in roles:
        oid=args["order_id"];pre=next(a for a in case["authority"] if a["order_id"]==oid)
        if args.get("approval_ref")==pre["ref"] and oid not in office["issued"]:
            return {"status":"returned","reason":"authority_not_issued"}
    return _origin(state,action,args)
