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
