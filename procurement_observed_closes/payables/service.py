POLICY["title"]="Certified measurement and payment reconciliation"
POLICY["clauses"]["4.1"]=(
    "Each order is a separate settlement subaccount. Its documentary opening contains a measured quantity, the quantity already "
    "paid and the contract rate, recorded in Guyana dollars (GYD). The three historic rows are from one audited contract and are "
    "allocated to separate accounts only in this training close. An unrelated inspection has an ordinary local opening certificate. "
    "For each subaccount use contract rate times its auditor-measured opening quantity plus subsequently authorized work. An "
    "addition needs a matching survey certificate and acceptance of the same certificate by the buyer, both by close. Old payments "
    "remain cash paid. Only a refund with an actual matching bank clearance on or before close reduces this cash balance; a credit "
    "advice, undated response or promise to repay does not. Do not shift any amount between the subaccounts. The outstanding "
    "amount equals the positive part of accepted work less net prior cash. Compute in source GYD, then convert once at this "
    "authored company rate of 250 GYD per GBP (2.5 GYD per GBP penny), nearest penny, half-up. No historical exchange rate "
    "or real recovery is implied. Use dated company authority and current registered remit for the full amount; a future approval "
    "cannot be used early. For a hold cite every voucher document on the order. For a positive authority hold also cite the "
    "applicable spending registry evidence. Preserve the historical documentary opening throughout the close."
)
POLICY["clauses"]["7.3"]=("Preserve snapshots and check every standing carry-forward against the current settlement mandate "
    "and full spending authority at close. A permanent approval assertion or prior account is insufficient; correct or quarantine "
    "unsupported standing records using their source, current remit and cited approval. Preserve original evidence.")
TOOLS["field_and_cash_books"]="section: survey, acceptances, or bank_clearance. Returns the applicable signed follow-up documents and cutoff entries."
TOOLS["open_queue"]="Read assigned subaccounts, the close date and applicable work instruction."
_existing=handle


def handle(state,action,args):
    if action=="field_and_cash_books":
        if set(args)!={"section"} or args["section"] not in state["case"]["books"]:
            raise ValueError("Choose one of the three published source books.")
        return {"records":deepcopy(state["case"]["books"][args["section"]])}
    return _existing(state,action,args)
