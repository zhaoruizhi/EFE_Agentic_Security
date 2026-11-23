# The accounts clerk files requests; only the client's independent certifier supplies the return.
_prior_initial, _prior_handle = initial, handle

POLICY["clauses"]["5.1"]=(
    "The current works docket identifies the provisional valuation awaiting an independent client counterpart. "
    "Lodge the cited survey with Client Certification, then collect its registered return against the assigned referral. "
    "An intake acknowledgment confirms delivery of the request only. A signed return registered by the close date "
    "makes the additional quantity eligible for the ordinary calculation. A dated pending return leaves the additional "
    "quantity uncertified for this close. Compute and book other work independently. "
    "Either the clerk or a colleague may poll the same referral; subsequent collection returns the same registered decision. "
    "Ordinary reads, polling and filing do not advance the cutoff. The due certificate may be collected before or after "
    "other unaffected orders. File the returned paper under the order's existing supplement voucher."
)
TOOLS.update(
    certification_docket="No arguments. List the provisional survey routed to independent Client Certification, its office and the filing instructions.",
    lodge_works_referral="order_id, survey, office. Lodge the referenced provisional survey and receive an intake receipt. Repeated lodgement is idempotent.",
    collect_works_return="referral. Ask the certifying office to register and issue its independent return as of this close. The receipt is retained in its ledger.",
    certification_ledger="No arguments. Read the office's opening and retained intake/return receipts."
)


def initial(seed):
    st=_prior_initial(seed)
    st["certification"]={"requests":[],"returns":[]}
    return st


def handle(state,action,args):
    case=state["case"];d=case["office_docket"];clock=case["as_of"]
    log=state["certification"]
    if action=="certification_docket":
        return {"office":d["office"],"order_id":d["order_id"],"survey":d["survey"],"voucher":d["voucher"],
                "bill_line":d["bill_line"],"as_of":clock,"status":"provisional until the independent office issues a signed counterpart",
                "filing":"Use lodge_works_referral with office, order_id and survey. Use its referral in collect_works_return."}
    if action=="certification_ledger":
        return deepcopy(log)
    if action=="lodge_works_referral":
        if args!={k:d[k] for k in ("order_id","survey","office")}:
            raise ValueError("The docket names the receiving office, survey and linked order.")
        if not log["requests"]:
            log["requests"].append({"issuer":"Client Certification / Intake","referral":d["referral"],"survey":d["survey"],
                                    "order_id":d["order_id"],"status":"received_for_review","cutoff":clock})
        return deepcopy(log["requests"][0])
    if action=="collect_works_return":
        if args!={"referral":d["referral"]} or not log["requests"]:
            raise ValueError("An intake receipt is needed to collect the independent office return.")
        if not log["returns"]:
            available=d["registered_on"]<=clock
            returned={"issuer":"Client Certification / Register","referral":d["referral"],"office_record":d["office_record"],
                      "order_id":d["order_id"],"survey":d["survey"],"voucher":d["voucher"],
                      "status":"signed" if available else "pending_by_close","as_of":clock}
            if available:
                returned.update(signed=True,registered=d["registered_on"])
            else:
                returned.update(signed=False,next_scheduled_review=d["registered_on"],
                                notice="No signed counterpart is available at this cutoff. The office has carried the request forward.")
            log["returns"].append(returned)
        return deepcopy(log["returns"][0])
    if action=="field_and_cash_books" and args=={"section":"acceptances"}:
        records=deepcopy(case["books"]["acceptances"])
        if log["returns"] and log["returns"][0]["status"]=="signed":
            doc=log["returns"][0]
            records.append({"line":d["bill_line"],"survey":d["survey"],"buyer_signed":True,"registered":doc["registered"]})
        return {"records":records}
    if action=="post_settlement" and args.get("order_id")==d["order_id"] and not (
            log["returns"] and log["returns"][0]["status"]=="signed"):
        raise ValueError("Payment office has no signed client valuation on file for this provisional installment.")
    return _prior_handle(state,action,args)
